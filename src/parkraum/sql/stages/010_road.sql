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

measured as (
    select
        r.*,
        i.cell_x,
        i.cell_y,
        i.is_output,
        i.is_computed,
        r.width_m is not null as is_width_tagged,
        coalesce(r.width_m, w.width_m, d.width_m)::double precision as carriageway_m,
        coalesce(s.left_m, 0) as strip_left_m,
        coalesce(s.right_m, 0) as strip_right_m
    from input_road as i
    inner join osm.road as r on i.way_id = r.way_id
    inner join param_road_width as d on d.road_class = 'default'
    left join param_road_width as w
        on w.road_class = case when r.service = 'driveway' then 'driveway' else r.highway end
    left join strip as s on r.way_id = s.way_id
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
    -- Die OSM-Linie liegt in der Mitte der freien Fahrgasse (ADR 0008).
    lane.half_m + m.strip_left_m as kerb_left_m,
    lane.half_m + m.strip_right_m as kerb_right_m,
    st_transform(m.geom, p.srid) as geom
from measured as m
cross join param as p
cross join lateral (
    select greatest(m.carriageway_m - m.strip_left_m - m.strip_right_m, 0) / 2 as half_m
) as lane;

alter table road add primary key (way_id);
create index on road using gist (geom);
analyze road;
