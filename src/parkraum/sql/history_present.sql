-- Heutiger Stand als eine Fassung je Straße, für history.sql (ADR 0027). Das alte Schema steht nur
-- in den Tags, die osm2pgsql zu jedem Way aufbewahrt.
create table history_place as
select id as place_id from core.statistics;

create table history_day as
select
    coalesce(
        (
            select p.value::timestamptz
            from osm.osm2pgsql_properties as p
            where p.property = 'current_timestamp'
        ),
        statement_timestamp()
    )::date as day;

create table road_state as
with nearby as materialized (
    select distinct r.way_id
    from meta.region_part as p
    inner join osm.road as r on p.geom && r.geom
    where not r.under_construction
),

side as (
    select
        n.way_id,
        s.side,
        case
            when ps.way_id is not null then 'new'
            when w.tags ?| array['parking:lane:both', 'parking:lane:' || s.side] then 'old'
            when r.highway not in ('service', 'pedestrian') then 'none'
        end as state,
        r.geom
    from nearby as n
    inner join osm.road as r on n.way_id = r.way_id
    inner join osm.planet_osm_ways as w on n.way_id = w.id
    cross join (values ('left'), ('right')) as s (side)
    left join osm.parking_side as ps on n.way_id = ps.way_id and s.side = ps.side
)

select
    d.day as from_day,
    null::date as to_day,
    l.state as left_state,
    r.state as right_state,
    st_transform(l.geom, 4326) as geom
from side as l
inner join side as r on l.way_id = r.way_id and r.side = 'right'
cross join history_day as d
where l.side = 'left' and (l.state is not null or r.state is not null);
