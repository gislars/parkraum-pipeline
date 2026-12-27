-- Straßen in metrischen Koordinaten mit Fahrbahnbreite und Lage beider Bordsteine.
create table road as
with strip as (
    -- Platz, den Parkstreifen auf der Fahrbahn belegen
    select
        ps.way_id,
        coalesce(sum(s.width_m) filter (where ps.side = 'left'), 0) as left_m,
        coalesce(sum(s.width_m) filter (where ps.side = 'right'), 0) as right_m
    from input_road as i
    inner join osm.parking_side as ps on i.way_id = ps.way_id
    left join param_strip_width as w on ps.orientation = w.orientation
    left join param_carriageway_share as c on ps.position = c.position
    cross join
        lateral (
            select coalesce(ps.strip_width_m, w.width_m) * c.share as width_m
        ) as s
    group by ps.way_id
),

sized as (
    select
        r.*,
        i.cell_x,
        i.cell_y,
        i.is_output,
        i.is_computed,
        r.width_m is not null as is_width_tagged,
        coalesce(r.width_m, w.width_m, d.width_m)::double precision as carriageway_m,
        coalesce(s.left_m, 0) as tagged_left_m,
        coalesce(s.right_m, 0) as tagged_right_m
    from input_road as i
    inner join osm.road as r on i.way_id = r.way_id
    inner join param_road_width as d on d.road_class = 'default'
    left join param_road_width as w
        on w.road_class = case when r.service = 'driveway' then 'driveway' else r.highway end
    left join strip as s on r.way_id = s.way_id
),

-- Fahrbahn neben jeder Seite mit `separate`, noch ohne die Flächen, die auf ihr liegen
separate_side as (
    select
        z.way_id,
        ps.side,
        st_buffer(
            st_offsetcurve(
                st_transform(z.geom, p.srid),
                case ps.side when 'left' then half.width_m / 2 else -half.width_m / 2 end
            ),
            half.width_m / 2,
            'endcap=flat'
        ) as geom
    from sized as z
    cross join param as p
    inner join osm.parking_side as ps on z.way_id = ps.way_id and ps.status = 'separate'
    cross join
        lateral (
            select (z.carriageway_m - z.tagged_left_m - z.tagged_right_m) / 2 as width_m
        ) as half
    where
        half.width_m > 0
        and z.way_id in (select ia.way_id from input_carriageway_area as ia)
),

-- Eine separat erfasste Fläche belegt die Fahrbahn wie ein Parkstreifen, auch wenn sie nur neben
-- einem Teil des Ways liegt oder nicht als Parkraum zählt (ADR 0008).
separate_strip as (
    select
        e.way_id,
        coalesce(max(w.width_m * c.share) filter (where e.side = 'left'), 0) as left_m,
        coalesce(max(w.width_m * c.share) filter (where e.side = 'right'), 0) as right_m
    from separate_side as e
    cross join param as p
    inner join input_carriageway_area as ia on e.way_id = ia.way_id
    inner join osm.parking_area as a on ia.osm_type = a.osm_type and ia.osm_id = a.osm_id
    inner join param_strip_width as w on w.orientation = coalesce(a.orientation, 'parallel')
    inner join param_carriageway_share as c on a.position = c.position
    where st_intersects(e.geom, st_transform(a.geom, p.srid))
    group by e.way_id
),

measured as (
    select
        z.*,
        z.tagged_left_m + coalesce(ss.left_m, 0) as strip_left_m,
        z.tagged_right_m + coalesce(ss.right_m, 0) as strip_right_m
    from sized as z
    left join separate_strip as ss on z.way_id = ss.way_id
)

select
    m.way_id,
    m.cell_x,
    m.cell_y,
    m.is_output,
    m.is_computed,
    m.highway,
    m.under_construction,
    m.service,
    m.name,
    m.oneway,
    m.operator_type,
    m.surface,
    m.has_track_left,
    m.has_track_right,
    m.highway = 'service' as is_service,
    m.is_width_tagged,
    m.strip_left_m + m.strip_right_m as strips_m,
    m.carriageway_m as width_m,
    -- Die OSM-Linie liegt in der Mitte der freien Fahrgasse. Bei einseitigem Längsparken gilt
    -- die Mitte der Fahrbahn, außer in Einbahnstraßen mit erfasster Breite (ADR 0008).
    case when centred.is_true then m.carriageway_m / 2 else lane.half_m + m.strip_left_m end
        as kerb_left_m,
    case when centred.is_true then m.carriageway_m / 2 else lane.half_m + m.strip_right_m end
        as kerb_right_m,
    st_transform(m.geom, p.srid) as geom
from measured as m
cross join param as p
cross join
    lateral (
        select greatest(m.carriageway_m - m.strip_left_m - m.strip_right_m, 0) / 2 as half_m
    ) as lane
inner join param_strip_width as parallel on parallel.orientation = 'parallel'
cross join
    lateral (
        select
            (not m.is_width_tagged or coalesce(m.oneway, 'no') not in ('yes', '-1'))
            and m.highway not in ('service', 'pedestrian')
            and least(m.strip_left_m, m.strip_right_m) = 0
            and greatest(m.strip_left_m, m.strip_right_m) <= parallel.width_m as is_true
    ) as centred;

alter table road add primary key (way_id);
-- Nur die Spalten der Verknüpfungen: Statistik über Geometrien kostet mehr, als sie hier nützt.
analyze road (way_id, is_output, is_computed, is_service, under_construction);
