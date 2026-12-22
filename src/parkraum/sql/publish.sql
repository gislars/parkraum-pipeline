-- Tauscht das fertige Ergebnis ein. Läuft in einer Transaktion: Leser sehen
-- entweder den alten oder den neuen Stand.
drop schema if exists core cascade;
alter schema build rename to core;

create schema if not exists api;
create schema if not exists legacy;

create view api.kerb_line as
select
    k.id,
    k.way_id,
    k.side,
    r.highway,
    r.name,
    r.surface,
    r.operator_type,
    r.width_m,
    k.status,
    k.position,
    k.orientation,
    k.capacity_tagged,
    k.fee,
    k.fee_conditional,
    k.access,
    k.zone,
    k.maxstay,
    k.restriction,
    k.restriction_conditional,
    k.offset_m,
    st_transform(k.geom, 4326) as geom
from core.kerb_line as k
inner join core.road as r on k.way_id = r.way_id;

create view api.segment as
select
    s.id,
    s.kerb_line_id,
    k.way_id,
    k.side,
    r.highway,
    r.name,
    r.surface,
    r.operator_type,
    r.width_m,
    k.position,
    k.orientation,
    s.length_m,
    s.capacity,
    s.capacity_source,
    k.fee,
    k.fee_conditional,
    k.access,
    k.zone,
    k.maxstay,
    k.restriction,
    k.restriction_conditional,
    st_transform(s.geom, 4326)::geometry (linestring, 4326) as geom
from core.segment as s
inner join core.kerb_line as k on s.kerb_line_id = k.id
inner join core.road as r on k.way_id = r.way_id;

create view api.space as
select
    p.id,
    p.segment_id,
    k.way_id,
    k.side,
    k.position,
    k.orientation,
    p.angle_deg,
    st_transform(p.geom, 4326)::geometry (point, 4326) as geom
from core.space as p
inner join core.segment as s on p.segment_id = s.id
inner join core.kerb_line as k on s.kerb_line_id = k.id;

create or replace view api.tag_issue as
select
    way_id,
    side,
    code,
    detail
from osm.tag_issue;

-- Übergang: alte Namen für bestehende Nutzer (docs/migration.md).
create view legacy.parking_segments as
select
    s.id,
    'W'::text as osm_type,
    s.way_id as osm_id,
    s.side,
    s.highway,
    s.name as highway_name,
    s.operator_type,
    s.width_m as highway_width_proc,
    s.surface,
    s.position,
    s.orientation,
    k.capacity_tagged as capacity_osm,
    case when k.capacity_tagged is not null then 'OSM' end as source_capacity_osm,
    s.capacity,
    case s.capacity_source when 'tag' then 'OSM' else s.capacity_source end as "source:capacity",
    k.offset_m as "offset",
    s.length_m as length,
    s.length_m / nullif(s.capacity, 0) as length_per_capacity,
    case
        when s.orientation is null then 'data_missing'
        when s.capacity = 0 then 'segment_too_small'
        else 'processed'
    end as capacity_status,
    s.geom
from api.segment as s
inner join core.kerb_line as k on s.kerb_line_id = k.id;

create view legacy.parking_spaces as
select
    p.id,
    p.way_id as osm_id,
    p.side,
    s.highway,
    s.name as highway_name,
    s.width_m as highway_width_proc,
    s.surface,
    p.orientation,
    p.position,
    s.capacity,
    case s.capacity_source when 'tag' then 'OSM' else s.capacity_source end as source_capacity,
    p.angle_deg as angle,
    p.geom
from api.space as p
inner join api.segment as s on p.segment_id = s.id;

create view legacy.parking_lanes as
select
    id,
    'W'::text as osm_type,
    way_id as osm_id,
    side,
    highway,
    name as "highway:name",
    operator_type,
    width_m as "highway:width_proc",
    surface,
    position,
    orientation,
    capacity_tagged as capacity_osm,
    offset_m as "offset",
    geom
from api.kerb_line;

-- Leserolle für Kartendienste: sieht nur die Ausgaben, kann nichts ändern.
do $$
begin
    if not exists (select 1 from pg_roles where rolname = 'parkraum_reader') then
        create role parkraum_reader nologin;
    end if;
end
$$;
grant usage on schema api, legacy to parkraum_reader;
grant select on all tables in schema api, legacy to parkraum_reader;
