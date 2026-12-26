-- Straßenverzeichnis für die Suche: je Straße und kleinstem Gebiet eine Zeile. Läuft direkt nach
-- statistics.sql und nutzt dessen Tabellen `place` und `area_part`.
create table street_part as
select
    p.id as place_id,
    a.area_km2,
    part.geom
from (
    -- Die Verwaltungsgrenze hat den besseren Namen als die gleich große Region.
    select distinct on (area_id)
        area_id,
        id,
        st_area(geom::geography) / 1000000 as area_km2
    from place
    order by area_id asc, admin_level desc nulls last, id asc
) as a
inner join place as p on a.id = p.id
inner join area_part as part on a.area_id = part.area_id;
create index on street_part using gist (geom);
analyze street_part;

delete from core.street;

insert into core.street (id, name, place_id, search_text, kerb_m, geom)
select
    min(way.way_id) as id,
    way.name,
    area.place_id,
    core.search_key(way.name) || ' '
    || core.search_key(min(place.name || array_to_string(place.regions, ''))) as search_text,
    -- Mit fester Reihenfolge, sonst wechseln Linienstücke und letzte Stelle der Summe je Lauf.
    sum(way.kerb_m order by way.way_id) as kerb_m,
    st_collectionextract(st_collect(way.geom order by way.way_id), 2) as geom
from (
    select
        way_id,
        name,
        sum(length_m order by id) as kerb_m,
        st_collect(geom order by id) as geom
    from core.kerb_line
    where name is not null
    group by way_id, name
) as way
cross join
    lateral (
        select part.place_id
        from street_part as part
        where st_intersects(part.geom, st_centroid(way.geom))
        order by part.area_km2, part.place_id
        limit 1
    ) as area
inner join place on area.place_id = place.id
group by way.name, area.place_id;
