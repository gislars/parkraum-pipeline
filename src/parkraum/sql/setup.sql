-- Steuerung: Regionen, Warteschlange und Protokoll. Bleibt immer erhalten.
create extension if not exists postgis;
create schema if not exists meta;

-- Leserolle für Kartendienste. Was sie lesen darf, steht in core.sql.
do $$
begin
    if not exists (select 1 from pg_roles where rolname = 'parkraum_reader') then
        create role parkraum_reader nologin;
    end if;
end
$$;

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
    st_startpoint(geom), st_startpoint(st_exteriorring(st_geometryn(geom, 1))), geom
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

-- Richtung einer Linie an der Stelle, die dem Punkt am nächsten liegt.
create or replace function meta.azimuth_beside(line geometry, near geometry)
returns double precision
language sql immutable parallel safe
return (
    select
        st_azimuth(
            st_lineinterpolatepoint(line, greatest(f.at - f.step, 0)),
            st_lineinterpolatepoint(line, least(f.at + f.step, 1))
        )
    from (
        select
            st_linelocatepoint(line, near) as at,
            0.5 / nullif(st_length(line), 0) as step
    ) as f
);

-- Eine Nummer je OSM-Objekt, denn Nodes, Ways und Relationen zählen jeweils für sich.
create or replace function meta.object_key(osm_type text, osm_id bigint) returns bigint
language sql immutable parallel safe
return osm_id * 4 + case osm_type when 'W' then 0 when 'R' then 1 else 2 end;

-- Kacheln aller Objekte in den Regionen: Was hier fehlt, wird nicht berechnet und beim Entfernen
-- einer Region gelöscht. PL/pgSQL, weil es die Rohdaten beim Anlegen noch nicht geben muss.
create or replace function meta.wanted_cell() returns table (x integer, y integer)
language plpgsql stable parallel safe
as $$
begin
    return query
    select
        meta.cell_x(r.geom) as x,
        meta.cell_y(r.geom) as y
    from meta.region_part as p
    inner join osm.road as r on st_intersects(r.geom, p.geom)
    union
    select
        meta.cell_x(a.geom),
        meta.cell_y(a.geom)
    from meta.region_part as p
    inner join osm.parking_area as a on st_intersects(a.geom, p.geom)
    union
    select
        meta.cell_x(l.geom),
        meta.cell_y(l.geom)
    from meta.region_part as p
    inner join osm.parking_lot as l on st_intersects(l.geom, p.geom)
    union
    select
        meta.cell_x(e.geom),
        meta.cell_y(e.geom)
    from meta.region_part as p
    inner join osm.parking_entrance as e on st_intersects(e.geom, p.geom);
end
$$;

-- Alle Ways, über die gleiche Parkstreifen von diesen Ways aus weiterlaufen (ADR 0013).
-- Findet eher zu viel: Ob ein Streifen unterwegs unterbrochen ist, zeigt erst die Berechnung.
-- Kapazitäten über `max_capacity` zählen wie dort nicht als Angabe.
drop function if exists meta.strip_chain(bigint[]);
create or replace function meta.strip_chain(
    start_ids bigint[], max_capacity double precision, min_cosine double precision
) returns table (way_id bigint)
language plpgsql stable parallel safe
as $$
begin
    return query
    with recursive parking as not materialized (
        select
            ps.way_id,
            ps.side,
            ps.orientation,
            (ps.capacity <= max_capacity) is true as has_capacity,
            -- Dieselben Regeln wie bei part_link in Stufe 060.
            row(
                ps.position, ps.fee, ps.fee_conditional, ps.access, ps.access_conditional,
                ps.zone, ps.maxstay, ps.maxstay_conditional, ps.restriction,
                ps.restriction_conditional, ps.disabled, ps.management, ps.restrictions,
                ps.restrictions_temporary, ps.access_type, ps.is_staggered
            ) as rules
        from osm.parking_side as ps
        where ps.status = 'parking'
    ),

    member as (
        select
            ps.way_id,
            ps.side
        from parking as ps
        where ps.way_id = any(start_ids)
        union
        select
            following.way_id,
            following.side
        from member as m
        inner join parking as own on m.way_id = own.way_id and m.side = own.side
        inner join osm.road as r on m.way_id = r.way_id
        cross join lateral (
            values
                (true, st_startpoint(r.geom), st_pointn(r.geom, 2)),
                (false, st_endpoint(r.geom), st_pointn(r.geom, -2))
        ) as o (is_start, geom, inner_geom)
        inner join osm.road as n on o.geom && n.geom and r.way_id != n.way_id
        cross join lateral (
            values
                (true, st_startpoint(n.geom), st_pointn(n.geom, 2)),
                (false, st_endpoint(n.geom), st_pointn(n.geom, -2))
        ) as f (is_start, geom, inner_geom)
        inner join parking as following
            on
                n.way_id = following.way_id
                and (own.side = following.side) = (o.is_start != f.is_start)
        where
            o.geom = f.geom
            -- Etwas großzügiger als kerb_link, das in anderen Koordinaten misst.
            and cos(st_azimuth(o.geom, o.inner_geom) - st_azimuth(f.geom, f.inner_geom))
            < 0.01 - min_cosine
            and not own.has_capacity
            and not following.has_capacity
            and own.orientation = following.orientation
            and own.rules is not distinct from following.rules
    )

    select distinct m.way_id
    from member as m;
end
$$;
