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
    -- Die OSM-Linie liegt nicht immer mittig: erst zur Mitte versetzen, dann beidseitig
    -- puffern. Einseitige Puffer brechen in GEOS an manchen Linien ab.
    st_buffer(
        case
            when abs(keep.left_m - keep.right_m) < 0.01 then arm_line.geom
            else st_offsetcurve(arm_line.geom, (keep.left_m - keep.right_m) / 2)
        end,
        (keep.left_m + keep.right_m) / 2,
        'endcap=flat'
    ) as geom
from parking_junction as j
cross join param as p
cross join lateral unnest(j.way_ids) as arm (way_id)
inner join road as r on arm.way_id = r.way_id
cross join
    lateral (
        select st_intersection(r.geom, st_buffer(j.geom, p.junction_reach_m)) as geom
    ) as arm_line
cross join lateral (
    select
        case
            when r.is_service then greatest(r.kerb_left_m, p.min_driveway_radius_m)
            else r.kerb_left_m + p.junction_clearance_m
        end as left_m,
        case
            when r.is_service then greatest(r.kerb_right_m, p.min_driveway_radius_m)
            else r.kerb_right_m + p.junction_clearance_m
        end as right_m
) as keep;

create index on junction_arm (junction_id);
analyze junction_arm;
