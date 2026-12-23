-- Steuerung: Regionen, Warteschlange und Protokoll. Bleibt immer erhalten.
create extension if not exists postgis;
create schema if not exists meta;

create table if not exists meta.setting (
    key text primary key,
    value text not null
);

create table if not exists meta.region (
    name text primary key check (name ~ '^[a-z0-9_-]+$'),
    source text not null,
    geom geometry (multipolygon, 3857) not null,
    created_at timestamptz not null default clock_timestamp()
);

-- Regionen in kleinen Stücken, damit große Grenzen schnell geprüft sind.
create table if not exists meta.region_part (
    region text not null references meta.region (name) on delete cascade,
    geom geometry (polygon, 3857) not null
);
create index if not exists region_part_geom_idx on meta.region_part using gist (geom);

-- Berechnete Kacheln (Zoom 15). Mit queued_at warten sie auf eine Neuberechnung.
create table if not exists meta.cell (
    x integer not null,
    y integer not null,
    priority smallint not null,
    queued_at timestamptz,
    processed_at timestamptz,
    error text,
    primary key (x, y)
);
create index if not exists cell_queue_idx on meta.cell (priority, queued_at)
where queued_at is not null;

create table if not exists meta.run (
    id bigint generated always as identity primary key,
    started_at timestamptz not null default clock_timestamp(),
    finished_at timestamptz,
    status text not null default 'running',
    cells integer not null default 0,
    message text
);

-- Für Datenbanken von vor der Einführung der Kacheln.
alter table meta.run add column if not exists cells integer not null default 0;

create table if not exists meta.run_stage (
    run_id bigint not null references meta.run (id) on delete cascade,
    stage text not null,
    seconds double precision not null,
    primary key (run_id, stage)
);

-- Jedes Objekt gehört zu der Kachel, in der sein erster Punkt liegt.
create or replace function meta.first_point(geom geometry) returns geometry
language sql immutable parallel safe
return coalesce(
    st_startpoint(geom), st_startpoint(st_exteriorring(st_geometryn(geom, 1)))
);

create or replace function meta.cell_x(geom geometry) returns integer
language sql immutable parallel safe
return floor((st_x(meta.first_point(geom)) + 20037508.342789244) / 1222.992452562495);

create or replace function meta.cell_y(geom geometry) returns integer
language sql immutable parallel safe
return floor((20037508.342789244 - st_y(meta.first_point(geom))) / 1222.992452562495);

-- Passende UTM-Zone einer Kachel, in Europa mit ETRS89.
create or replace function meta.utm_srid(x integer, y integer) returns integer
language sql immutable parallel safe
return case
    when y >= 16384 then 32700
    when x * 60 / 32768 between 27 and 37 then 25800
    else 32600
end + x * 60 / 32768 + 1;

-- Meter in der Natur als Länge in EPSG:3857 an dieser Stelle.
create or replace function meta.web_meters(meters double precision, geom geometry)
returns double precision
language sql immutable parallel safe
return meters * cosh(greatest(abs(st_ymin(geom)), abs(st_ymax(geom))) / 6378137);
