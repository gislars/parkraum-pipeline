-- Knoten, an denen mindestens drei Straßenarme zusammentreffen. Zwei Arme sind
-- nur eine fortgesetzte Straße, die in OSM geteilt wurde.
create table junction as
with vertex as (
    select
        r.way_id,
        d.geom,
        case when d.path[1] in (1, st_npoints(r.geom)) then 1 else 2 end as arms
    from road as r
    cross join lateral st_dumppoints(r.geom) as d
)

select
    row_number() over () as id,
    geom,
    array_agg(distinct way_id) as way_ids
from vertex
group by geom
having sum(arms) >= 3 and count(distinct way_id) >= 2;

alter table junction add primary key (id);

-- Je Knoten und Straße die Fläche, die in den anderen Straßen frei bleiben muss. Nur dort, wo
-- eine der Straßen einen Parkstreifen hat, sonst gibt es nichts freizuhalten.
create table junction_arm as
with parking_way as (
    select distinct k.way_id
    from strip_kerb as sk
    inner join kerb_line as k on sk.kerb_line_id = k.id
),

parking_junction as (
    select distinct
        j.id,
        j.geom,
        j.way_ids
    from junction as j
    cross join lateral unnest(j.way_ids) as arm (way_id)
    inner join parking_way as w on arm.way_id = w.way_id
)

select
    j.id as junction_id,
    r.way_id,
    r.is_service,
    -- Endet die Straße hier, zeigt dieser Punkt, auf welcher Seite der anderen sie liegt.
    case
        when st_equals(j.geom, st_startpoint(r.geom)) and not st_isclosed(r.geom)
            then st_lineinterpolatepoint(r.geom, away.share)
        when st_equals(j.geom, st_endpoint(r.geom)) and not st_isclosed(r.geom)
            then st_lineinterpolatepoint(r.geom, 1 - away.share)
    end as away,
    area.geom,
    -- Größerer Abstand vor der Kreuzung für Straßen mit Radweg (ADR 0028).
    area.cycle_track_geom
from parking_junction as j
cross join param as p
cross join lateral unnest(j.way_ids) as arm (way_id)
inner join road as r on arm.way_id = r.way_id
cross join
    lateral (
        select least(p.junction_reach_m / 2 / st_length(r.geom), 1) as share
    ) as away
cross join
    lateral (
        select st_intersection(r.geom, st_buffer(j.geom, p.junction_reach_m)) as geom
    ) as arm_line
cross join lateral (
    select
        (array_agg(f.geom) filter (where not c.is_cycle_track))[1] as geom,
        (array_agg(f.geom) filter (where c.is_cycle_track and not r.is_service))[1]
            as cycle_track_geom
    from (
        values (false, p.junction_clearance_m), (true, p.junction_clearance_cycle_track_m)
    ) as c (is_cycle_track, clearance_m)
    cross join
        lateral (
            select
                case
                    when r.is_service then greatest(r.kerb_left_m, p.min_driveway_radius_m)
                    else r.kerb_left_m + c.clearance_m
                end as left_m,
                case
                    when r.is_service then greatest(r.kerb_right_m, p.min_driveway_radius_m)
                    else r.kerb_right_m + c.clearance_m
                end as right_m
        ) as keep
    -- Die OSM-Linie liegt nicht immer mittig: erst zur Mitte versetzen, dann beidseitig
    -- puffern. Einseitige Puffer brechen in GEOS an manchen Linien ab.
    cross join lateral (
        select
            st_buffer(
                case
                    when abs(keep.left_m - keep.right_m) < 0.01 then arm_line.geom
                    else st_offsetcurve(arm_line.geom, (keep.left_m - keep.right_m) / 2)
                end,
                (keep.left_m + keep.right_m) / 2,
                'endcap=flat'
            ) as geom
    ) as f
) as area;

create index on junction_arm (junction_id);
analyze junction_arm;
