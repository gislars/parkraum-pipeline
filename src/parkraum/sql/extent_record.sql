-- Zählt die Knoten nach Lage (ADR 0041). Gerechnet wird mit Feldern von 0,01 Grad (rund 1,1 mal
-- 0,7 km) statt mit jedem einzelnen Knoten. Es zählt die Mitte des Felds.
insert into meta.raw_extent (basis, region_nodes, margin_nodes, outside_nodes)
with field as materialized (
    select
        lon / 100000 as x,
        lat / 100000 as y,
        count(*) as nodes
    from osm.planet_osm_nodes
    group by lon / 100000, lat / 100000
),

center as (
    select
        nodes,
        -- EPSG:3857 streckt Längen mit der geografischen Breite.
        5000 / cos(radians((y + 0.5) / 100)) as margin,
        st_transform(st_setsrid(st_point((x + 0.5) / 100, (y + 0.5) / 100), 4326), 3857) as geom
    from field
),

place as (
    select
        c.nodes,
        (
            select count(*) > 0 from meta.region_part as p
            where st_intersects(p.geom, c.geom)
        ) as is_inside,
        (
            select count(*) > 0 from meta.region_part as p
            where st_dwithin(p.geom, c.geom, c.margin)
        ) as is_near
    from center as c
)

select
    current_setting('parkraum.basis') as basis,
    coalesce(sum(nodes) filter (where is_inside), 0) as region_nodes,
    coalesce(sum(nodes) filter (where is_near and not is_inside), 0) as margin_nodes,
    coalesce(sum(nodes) filter (where not is_near), 0) as outside_nodes
from place;
