-- Straßennetz einer Region (ADR 0037), auf Abruf aus dem veröffentlichten Ergebnis.
-- `target_region` enthält ihren Namen, `param.srid` ihre UTM-Zone.
-- Ohne Statistik erwartet der Planer hier 140 Zeilen statt einer. Über drei Verknüpfungen werden
-- daraus Milliarden Straßen und ein sehr langsamer Plan.
analyze param;

create table region_area as
select p.geom
from meta.region_part as p
inner join target_region as t on p.region = t.name;
create index on region_area using gist (geom);
analyze region_area;

-- Zufahrten würden Straßen an jeder Einfahrt zerteilen.
create view network_road as
select
    way_id,
    highway,
    name,
    oneway,
    geom
from osm.road
where highway != 'service' and not under_construction;

-- Ein Abschnitt kann weit über die Grenze reichen. Wo nur ein einziger Way anschließt oder einer
-- mit demselben Namen, geht er weiter. So hängt seine Kennung nicht davon ab, welche Region gerade
-- berechnet wird.
create table reached_way as
with recursive reached as (
    select r.way_id
    from region_area as a
    cross join param as p
    inner join network_road as r
        on st_dwithin(r.geom, a.geom, meta.web_meters(p.network_context_m, a.geom))
    union
    select o.way_id
    from reached as d
    inner join osm.road as r on d.way_id = r.way_id
    cross join lateral (
        select n.way_id
        from (values (st_startpoint(r.geom)), (st_endpoint(r.geom))) as e (geom)
        cross join
            lateral (
                select min(t.way_id) as way_id
                from network_road as t
                where st_intersects(t.geom, e.geom) and t.way_id != d.way_id
                having count(*) = 1
            ) as n
        union all
        select n.way_id
        from network_road as n
        where n.name = r.name and st_intersects(n.geom, r.geom)
    ) as o
)

select
    d.way_id,
    r.geom
from reached as d
inner join osm.road as r on d.way_id = r.way_id;

-- Kreuzungen außerhalb entstehen erst mit den Straßen, die dort abzweigen.
create table network_way as
with outside as (
    select w.geom
    from reached_way as w
    cross join param as p
    where
        exists (
            select 1
            from
                (
                    values (st_startpoint(w.geom)), (st_endpoint(w.geom))
                ) as e (geom)
            where
                not exists (
                    select 1 from region_area as a
                    where
                        st_dwithin(
                            e.geom, a.geom, meta.web_meters(p.network_context_m, e.geom)
                        )
                )
        )
),

wanted as (
    select way_id from reached_way
    union
    select r.way_id
    from outside as o
    cross join param as p
    inner join network_road as r
        on st_dwithin(r.geom, o.geom, meta.web_meters(p.network_context_m, o.geom))
)

select
    r.way_id,
    r.highway,
    r.name,
    case
        when r.oneway = '-1' then -1
        when r.oneway = 'yes' then 1
        -- Im Kreisverkehr gilt die Einbahnrichtung auch ohne Tag.
        when
            r.oneway is null and w.tags ->> 'junction' in ('roundabout', 'circular')
            then 1
        else 0
    end as flow,
    coalesce(w.tags ->> 'junction' in ('roundabout', 'circular'), false) as is_circular,
    w.nodes,
    st_transform(r.geom, p.srid::integer) as geom
from wanted as d
cross join param as p
inner join osm.road as r on d.way_id = r.way_id
inner join osm.planet_osm_ways as w on r.way_id = w.id;
create unique index on network_way (way_id);
analyze network_way;
