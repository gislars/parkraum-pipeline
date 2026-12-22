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

-- Je Knoten und Straße die Fläche, die in den anderen Straßen frei bleiben muss.
create table junction_arm as
select
    j.id as junction_id,
    r.way_id,
    r.is_service,
    st_buffer(
        st_intersection(r.geom, st_buffer(j.geom, p.junction_reach_m)),
        case
            when r.is_service then greatest(r.width_m / 2, p.min_driveway_radius_m)
            else r.width_m / 2 + p.junction_clearance_m
        end,
        'endcap=flat'
    ) as geom
from junction as j
cross join param as p
cross join lateral unnest(j.way_ids) as arm (way_id)
inner join road as r on arm.way_id = r.way_id;

create index on junction_arm (junction_id);
analyze junction_arm;
