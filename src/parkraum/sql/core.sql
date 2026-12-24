-- Ergebnis und öffentliche Views. Ändert sich diese Datei, wird das Ergebnis neu
-- angelegt und vollständig berechnet.
drop schema if exists core cascade;
drop schema if exists api cascade;
drop schema if exists legacy cascade;
create schema core;
create schema api;
create schema legacy;

create table core.kerb_line (
    id bigint primary key,
    cell_x integer not null,
    cell_y integer not null,
    way_id bigint not null,
    side text not null,
    highway text not null,
    name text,
    surface text,
    operator_type text,
    width_m double precision not null,
    status text not null,
    position text,
    orientation text,
    capacity_tagged integer,
    fee text,
    fee_conditional text,
    access text,
    zone text,
    maxstay text,
    restriction text,
    restriction_conditional text,
    offset_m double precision not null,
    length_m double precision not null,
    geom geometry (geometry, 4326) not null
);
create index on core.kerb_line (cell_x, cell_y);
create index on core.kerb_line (way_id);
create index on core.kerb_line using gist (geom);

create table core.segment (
    id bigint primary key,
    cell_x integer not null,
    cell_y integer not null,
    strip_id bigint not null,
    kerb_line_id bigint not null,
    area_id bigint,
    node_id bigint,
    way_id bigint not null,
    side text not null,
    highway text not null,
    name text,
    surface text,
    operator_type text,
    width_m double precision not null,
    position text,
    orientation text,
    length_m double precision not null,
    capacity integer,
    capacity_source text,
    capacity_tagged integer,
    disabled text,
    fee text,
    fee_conditional text,
    access text,
    zone text,
    maxstay text,
    restriction text,
    restriction_conditional text,
    access_conditional text,
    maxstay_conditional text,
    management text not null,
    restrictions text[] not null,
    restrictions_temporary text[] not null,
    access_type text not null,
    is_staggered boolean not null,
    offset_m double precision not null,
    geom geometry (linestring, 4326) not null
);
create index on core.segment (cell_x, cell_y);
create index on core.segment (strip_id);
create index on core.segment (way_id);
create index on core.segment using gist (geom);

create table core.space (
    id bigint primary key,
    cell_x integer not null,
    cell_y integer not null,
    strip_id bigint not null,
    segment_id bigint not null,
    angle_deg double precision not null,
    geom geometry (point, 4326) not null
);
create index on core.space (cell_x, cell_y);
create index on core.space (strip_id);
create index on core.space using gist (geom);

create table core.parking_lot (
    id bigint primary key,
    cell_x integer not null,
    cell_y integer not null,
    osm_type text not null,
    osm_id bigint not null,
    kind text not null,
    name text,
    operator_type text,
    levels integer,
    area_m2 double precision not null,
    capacity integer,
    capacity_source text,
    fee text,
    fee_conditional text,
    access text,
    zone text,
    maxstay text,
    restriction text,
    restriction_conditional text,
    access_conditional text,
    maxstay_conditional text,
    disabled text,
    management text not null,
    restrictions text[] not null,
    restrictions_temporary text[] not null,
    access_type text not null,
    geom geometry (geometry, 4326) not null
);
create index on core.parking_lot (cell_x, cell_y);
create index on core.parking_lot using gist (geom);

create table core.parking_entrance (
    id bigint primary key,
    cell_x integer not null,
    cell_y integer not null,
    kind text,
    capacity_tagged integer,
    access text,
    access_type text not null,
    geom geometry (point, 4326) not null
);
create index on core.parking_entrance (cell_x, cell_y);
create index on core.parking_entrance using gist (geom);

create table core.cutout (
    cell_x integer not null,
    cell_y integer not null,
    strip_id bigint not null,
    reason text not null,
    geom geometry (geometry, 4326) not null
);
create index on core.cutout (cell_x, cell_y);

create table core.tag_issue (
    cell_x integer not null,
    cell_y integer not null,
    osm_type text not null,
    osm_id bigint not null,
    side text,
    code text not null,
    detail text not null
);
create index on core.tag_issue (cell_x, cell_y);

create view api.kerb_line as
select
    id,
    way_id,
    side,
    highway,
    name,
    surface,
    operator_type,
    width_m,
    status,
    position,
    orientation,
    capacity_tagged,
    fee,
    fee_conditional,
    access,
    zone,
    maxstay,
    restriction,
    restriction_conditional,
    offset_m,
    length_m,
    geom
from core.kerb_line;

create view api.segment as
select
    id,
    kerb_line_id,
    area_id,
    node_id,
    way_id,
    side,
    highway,
    name,
    surface,
    operator_type,
    width_m,
    position,
    orientation,
    length_m,
    capacity,
    capacity_source,
    disabled,
    fee,
    fee_conditional,
    access,
    zone,
    maxstay,
    restriction,
    restriction_conditional,
    access_conditional,
    maxstay_conditional,
    management,
    restrictions,
    restrictions_temporary,
    access_type,
    is_staggered,
    geom
from core.segment;

create view api.space as
select
    p.id,
    p.segment_id,
    s.way_id,
    s.side,
    s.position,
    s.orientation,
    p.angle_deg,
    p.geom
from core.space as p
inner join core.segment as s on p.segment_id = s.id;

create view api.parking_lot as
select
    id,
    osm_type,
    osm_id,
    kind,
    name,
    operator_type,
    levels,
    area_m2,
    capacity,
    capacity_source,
    fee,
    fee_conditional,
    access,
    zone,
    maxstay,
    restriction,
    restriction_conditional,
    access_conditional,
    maxstay_conditional,
    disabled,
    management,
    restrictions,
    restrictions_temporary,
    access_type,
    geom
from core.parking_lot;

create view api.parking_entrance as
select
    id,
    kind,
    capacity_tagged,
    access,
    access_type,
    geom
from core.parking_entrance;

create view api.tag_issue as
select
    osm_type,
    osm_id,
    side,
    code,
    detail
from core.tag_issue;

create view api.region as
select
    name,
    source,
    st_transform(geom, 4326)::geometry (multipolygon, 4326) as geom
from meta.region;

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
    s.capacity_tagged as capacity_osm,
    case when s.capacity_tagged is not null then 'OSM' end as source_capacity_osm,
    s.capacity,
    case s.capacity_source when 'tag' then 'OSM' else s.capacity_source end as "source:capacity",
    s.offset_m as "offset",
    s.length_m as length,
    s.length_m / nullif(s.capacity, 0) as length_per_capacity,
    case
        when s.orientation is null then 'data_missing'
        when s.capacity = 0 then 'segment_too_small'
        else 'processed'
    end as capacity_status,
    s.access_type as parking_access_type,
    array_remove(array[nullif(s.management, 'unknown')], null)
    || s.restrictions
    || array(
        select t.name
        from unnest(s.restrictions_temporary) with ordinality as t (name, place)
        where t.name != all(s.restrictions)
        order by t.place
    ) as condition_class,
    s.geom
from core.segment as s;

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
