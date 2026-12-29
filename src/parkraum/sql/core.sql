-- Ergebnis und öffentliche Views. Ändert sich diese Datei, wird das Ergebnis neu
-- angelegt und vollständig berechnet.
drop schema if exists core cascade;
drop schema if exists api cascade;
drop schema if exists legacy cascade;
drop schema if exists processing cascade;
create schema core;
create schema api;
create schema processing;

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
    -- nur an Seiten ohne Parken, für processing.parking_segments
    gap_geom geometry (linestring, 4326),
    geom geometry (geometry, 4326) not null
);
create index on core.kerb_line using gist (gap_geom) where gap_geom is not null;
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
    is_remnant boolean not null,
    offset_m double precision not null,
    lane_width_m double precision not null,
    label_geom geometry (point, 4326),
    geom geometry (linestring, 4326) not null
);
create index on core.segment (area_id) where area_id is not null;
create index on core.segment using gist (label_geom);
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
-- Für Anwendungen, die Stellplätze eines Segments über die API abfragen
create index on core.space (segment_id);
create index on core.space using gist (geom);

create table core.parking_area (
    id bigint primary key,
    cell_x integer not null,
    cell_y integer not null,
    osm_type text not null,
    osm_id bigint not null,
    position text not null,
    orientation text,
    capacity_tagged integer,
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
create index on core.parking_area (cell_x, cell_y);
create index on core.parking_area using gist (geom);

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
    kind text,
    -- Straße des Streifens, nicht die Straße, die ihn sperrt
    name text,
    -- ganze Fläche der Regel, für die alte Schnittstelle
    geom geometry (geometry, 4326) not null,
    -- nur das Stück, das vom Streifen abgeht; leer, wenn die Fläche ihn nicht trifft
    trimmed_geom geometry (geometry, 4326)
);
create index on core.cutout using gist (geom);
create index on core.cutout using gist (trimmed_geom);
create index on core.cutout (cell_x, cell_y);

create table core.tag_issue (
    cell_x integer not null,
    cell_y integer not null,
    osm_type text not null,
    osm_id bigint not null,
    side text,
    code text not null,
    detail text not null,
    geom geometry (point, 4326) not null
);
create index on core.tag_issue (cell_x, cell_y);
create index on core.tag_issue using gist (geom);

-- Kennzahlen je Gebiet, neu berechnet bei jedem Export (sql/statistics.sql).
create table core.statistics (
    id text primary key,
    relation_id bigint,
    name text not null,
    admin_level text,
    regions text[] not null,
    area_km2 double precision not null,
    kerb_km double precision not null,
    kerb_recorded_km double precision not null,
    coverage_percent double precision,
    parking_km double precision not null,
    parking_km_without_capacity double precision not null,
    capacity integer not null,
    capacity_estimated integer not null,
    capacity_public integer not null,
    capacity_free integer not null,
    capacity_paid integer not null,
    capacity_mixed integer not null,
    capacity_residents integer not null,
    capacity_management_unknown integer not null,
    capacity_restricted integer not null,
    capacity_on_kerb integer not null,
    capacity_position_lane integer not null,
    capacity_position_street_side integer not null,
    capacity_position_half_on_kerb integer not null,
    capacity_position_on_kerb integer not null,
    capacity_position_shoulder integer not null,
    capacity_position_other integer not null,
    capacity_orientation_parallel integer not null,
    capacity_orientation_diagonal integer not null,
    capacity_orientation_perpendicular integer not null,
    capacity_orientation_unknown integer not null,
    lot_capacity integer not null,
    lot_capacity_public integer not null,
    lot_capacity_estimated integer not null,
    open_cells integer not null,
    calculated_at timestamptz not null,
    is_comparable boolean not null,
    kerb_parking_km double precision not null,
    kerb_no_parking_km double precision not null,
    kerb_separate_km double precision not null,
    kerb_unknown_km double precision not null,
    capacity_disabled integer not null,
    capacity_disabled_private integer not null,
    capacity_loading integer not null,
    capacity_charging integer not null,
    capacity_car_sharing integer not null,
    capacity_restricted_temporary integer not null,
    capacity_loading_temporary integer not null,
    capacity_area_m2 double precision not null,
    osm_timestamp timestamptz,
    capacity_rule_free integer not null,
    capacity_rule_paid integer not null,
    capacity_rule_mixed integer not null,
    capacity_rule_residents integer not null,
    capacity_rule_reserved integer not null,
    capacity_rule_unknown integer not null,
    -- Straßenlänge nach Parkposition, nur für processing.boundaries_stats
    road_km double precision not null,
    road_lane_km double precision not null,
    road_street_side_km double precision not null,
    road_on_kerb_km double precision not null,
    road_half_on_kerb_km double precision not null,
    road_unknown_km double precision not null,
    geom geometry (multipolygon, 4326) not null
);
create index on core.statistics using gist (geom);

-- Schreibweisen vereinheitlichen: „Karl-Marx-Str.“ und „karl marx strasse“ sind dasselbe.
create function core.search_key(name text) returns text
language sql immutable parallel safe
return regexp_replace(
    replace(
        replace(replace(replace(replace(lower(name), 'ß', 'ss'), 'ä', 'ae'), 'ö', 'oe'), 'ü', 'ue'),
        'strasse',
        'str'
    ),
    '[^[:alnum:]]',
    '',
    'g'
);

-- Straßenverzeichnis, neu berechnet zusammen mit den Kennzahlen (sql/street.sql).
create table core.street (
    -- kleinste way_id der Straße in diesem Gebiet
    id bigint primary key,
    name text not null,
    place_id text not null,
    -- Vereinheitlichter Name, dahinter Gebiet und Regionen. Mit `main` lagert PostgreSQL zuerst die
    -- große Geometrie aus, sonst liest jede Suche Tausende ausgelagerte Texte.
    search_text text storage main not null,
    -- Länge ihrer Straßenseiten, damit kurze Reste jenseits einer Grenze hinten stehen
    kerb_m double precision not null,
    geom geometry (multilinestring, 4326) not null
);
create index on core.street using gist (geom);

-- Straßennetz je Region, neu berechnet auf Abruf (sql/network). An einer Grenze kann eine Kante in
-- zwei Regionen stehen, ihre Kennung ist dann dieselbe.
create table core.street_section (
    region text not null,
    id text not null,
    name text,
    highway text not null,
    is_highway_mixed boolean not null,
    from_street text,
    to_street text,
    from_junction_id bigint not null,
    to_junction_id bigint not null,
    from_geom geometry (point, 4326) not null,
    to_geom geometry (point, 4326) not null,
    is_dual_carriageway boolean not null,
    length_m double precision not null,
    coverage_percent double precision,
    parking_m double precision not null,
    capacity_per_100_m double precision not null,
    capacity_median integer not null,
    capacity integer not null,
    capacity_estimated integer not null,
    capacity_on_kerb integer not null,
    capacity_rule_free integer not null,
    capacity_rule_paid integer not null,
    capacity_rule_mixed integer not null,
    capacity_rule_residents integer not null,
    capacity_rule_reserved integer not null,
    capacity_rule_unknown integer not null,
    capacity_unrestricted integer not null,
    capacity_restricted_temporary integer not null,
    capacity_loading integer not null,
    capacity_loading_temporary integer not null,
    calculated_at timestamptz not null,
    geom geometry (multilinestring, 4326) not null,
    primary key (id, region)
);
create index on core.street_section (region);
create index on core.street_section using gist (geom);

create table core.street_section_side (
    region text not null,
    id text not null,
    street_section_id text not null,
    edge_id text not null,
    -- in Richtung der Kante
    side text not null,
    -- Himmelsrichtung, in der diese Seite liegt: N, NE, E und so weiter. Ein Ring hat keine.
    compass text,
    is_median boolean not null,
    from_street text,
    to_street text,
    length_m double precision not null,
    coverage_percent double precision,
    parking_m double precision not null,
    no_parking_m double precision not null,
    capacity integer not null,
    capacity_estimated integer not null,
    capacity_on_kerb integer not null,
    capacity_rule_free integer not null,
    capacity_rule_paid integer not null,
    capacity_rule_mixed integer not null,
    capacity_rule_residents integer not null,
    capacity_rule_reserved integer not null,
    capacity_rule_unknown integer not null,
    capacity_unrestricted integer not null,
    capacity_restricted_temporary integer not null,
    capacity_loading integer not null,
    capacity_loading_temporary integer not null,
    geom geometry (linestring, 4326) not null,
    primary key (region, id)
);
create index on core.street_section_side (street_section_id);
create index on core.street_section_side using gist (geom);

create table core.network_edge (
    region text not null,
    id text not null,
    street_section_id text,
    name text,
    highway text not null,
    from_node_id bigint not null,
    to_node_id bigint not null,
    from_street text,
    to_street text,
    is_oneway boolean not null,
    is_dual_carriageway boolean not null,
    -- Stück im Inneren einer Kreuzung, ohne Stellplätze
    is_connector boolean not null,
    length_m double precision not null,
    capacity integer not null,
    capacity_left integer not null,
    capacity_right integer not null,
    lane_width_min_m double precision,
    way_ids bigint[] not null,
    geom geometry (linestring, 4326) not null,
    primary key (region, id)
);
create index on core.network_edge using gist (geom);

create table core.network_node (
    region text not null,
    id bigint not null,
    junction_id bigint not null,
    kind text not null,
    arms integer not null,
    geom geometry (point, 4326) not null,
    primary key (region, id)
);

-- Parkstreifen mit ihrer Lage auf der Kante, alle übrigen Angaben stehen am Segment
create table core.network_strip (
    region text not null,
    edge_id text not null,
    segment_id bigint not null,
    side text not null,
    start_m double precision not null,
    end_m double precision not null,
    length_m double precision not null,
    capacity integer,
    geom geometry (linestring, 4326) not null
);
create index on core.network_strip (region, edge_id);
create index on core.network_strip (segment_id);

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

-- Bewirtschaftung, wie sie für alle gilt: Reservierte Plätze sind auch ohne Gebühr nicht kostenlos.
create function core.parking_rule(management text, restrictions text[]) returns text
language sql immutable parallel safe
return case
    when restrictions <@ array['time_limited', 'vehicle_restriction'] then management
    else 'reserved'
end;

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
    lane_width_m,
    core.parking_rule(management, restrictions) as parking_rule,
    is_remnant,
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

create view api.parking_area as
select
    a.id,
    a.osm_type,
    a.osm_id,
    a.position,
    a.orientation,
    s.capacity,
    s.capacity_source,
    a.fee,
    a.fee_conditional,
    a.access,
    a.zone,
    a.maxstay,
    a.restriction,
    a.restriction_conditional,
    a.access_conditional,
    a.maxstay_conditional,
    a.disabled,
    a.management,
    a.restrictions,
    a.restrictions_temporary,
    a.access_type,
    a.geom
from core.parking_area as a
left join lateral (
    select
        sum(g.capacity)::integer as capacity,
        min(g.capacity_source) as capacity_source
    from core.segment as g
    where g.area_id = case a.osm_type when 'R' then -a.osm_id else a.osm_id end
) as s on a.osm_type != 'N';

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

-- Je Streifen nur das Stück, das wirklich abgeht: Die ganze Fläche einer Kreuzung läge auch auf
-- Streifen, für die sie nicht gilt. Doppelte Einträge stehen hier nur einmal.
create view api.cutout as
select
    reason,
    kind,
    string_agg(distinct name, ', ' order by name) as streets,
    trimmed_geom as geom
from core.cutout
where trimmed_geom is not null
group by reason, kind, trimmed_geom;

create view api.tag_issue as
select
    osm_type,
    osm_id,
    side,
    code,
    detail,
    geom
from core.tag_issue;

create view api.statistics as
select
    id,
    relation_id,
    name,
    admin_level,
    regions,
    area_km2,
    kerb_km,
    kerb_recorded_km,
    coverage_percent,
    parking_km,
    parking_km_without_capacity,
    capacity,
    capacity_estimated,
    capacity_public,
    capacity_free,
    capacity_paid,
    capacity_mixed,
    capacity_residents,
    capacity_management_unknown,
    capacity_restricted,
    capacity_on_kerb,
    capacity_position_lane,
    capacity_position_street_side,
    capacity_position_half_on_kerb,
    capacity_position_on_kerb,
    capacity_position_shoulder,
    capacity_position_other,
    capacity_orientation_parallel,
    capacity_orientation_diagonal,
    capacity_orientation_perpendicular,
    capacity_orientation_unknown,
    lot_capacity,
    lot_capacity_public,
    lot_capacity_estimated,
    open_cells,
    calculated_at,
    is_comparable,
    kerb_parking_km,
    kerb_no_parking_km,
    kerb_separate_km,
    kerb_unknown_km,
    capacity_disabled,
    capacity_disabled_private,
    capacity_loading,
    capacity_charging,
    capacity_car_sharing,
    capacity_restricted_temporary,
    capacity_loading_temporary,
    capacity_area_m2,
    osm_timestamp,
    capacity_rule_free,
    capacity_rule_paid,
    capacity_rule_mixed,
    capacity_rule_residents,
    capacity_rule_reserved,
    capacity_rule_unknown,
    geom
from core.statistics;

create view api.region as
select
    name,
    source,
    st_transform(geom, 4326)::geometry (multipolygon, 4326) as geom
from meta.region;

create view api.street as
select
    s.id,
    s.name,
    p.name as place,
    p.regions,
    s.geom
from core.street as s
inner join core.statistics as p on s.place_id = p.id;

-- Jedes Wort muss im Namen der Straße, des Gebiets oder der Region stehen: „karl marx str britz“.
-- Mit den Rechten des Besitzers, denn die Leserolle sieht nur `api`.
create function api.search_street(query text default '')
returns table (id bigint, name text, place text, regions text[], geom geometry (point, 4326))
language sql stable security definer
set search_path = pg_catalog, public, pg_temp
as $$
    with word as materialized (
        select
            array_agg(core.search_key(w)) as parts,
            core.search_key(left(query, 100)) as whole
        from regexp_split_to_table(left(query, 100), '[^[:alnum:]]+') as w
        where w != ''
    )
    select
        s.id,
        s.name,
        p.name,
        p.regions,
        st_pointonsurface(s.geom)
    from word
    inner join core.street as s
        on not exists (select 1 from unnest(word.parts) as part where strpos(s.search_text, part) = 0)
    inner join core.statistics as p on s.place_id = p.id
    where word.parts is not null
    order by
        starts_with(s.search_text, word.whole) desc,
        starts_with(s.search_text, word.parts[1]) desc,
        length(s.name),
        s.name,
        s.kerb_m desc,
        s.id
    limit 100
$$;

-- Straßennetz (ADR 0037), Namen und Spalten sind vorläufig. Überlappen sich Regionen, steht ein
-- Abschnitt in beiden, hier nur einmal.
create view api.street_section as
select
    t.id,
    t.name,
    t.highway,
    t.from_street,
    t.to_street,
    t.from_junction_id,
    t.to_junction_id,
    st_x(t.from_geom) as from_lon,
    st_y(t.from_geom) as from_lat,
    st_x(t.to_geom) as to_lon,
    st_y(t.to_geom) as to_lat,
    t.is_dual_carriageway,
    t.length_m,
    t.coverage_percent,
    t.parking_m,
    t.capacity_per_100_m,
    t.capacity_median,
    t.capacity,
    t.capacity_estimated,
    t.capacity_on_kerb,
    t.capacity_rule_free,
    t.capacity_rule_paid,
    t.capacity_rule_mixed,
    t.capacity_rule_residents,
    t.capacity_rule_reserved,
    t.capacity_rule_unknown,
    t.capacity_unrestricted,
    t.capacity_restricted_temporary,
    t.capacity_loading,
    t.capacity_loading_temporary,
    t.is_highway_mixed,
    t.geom
from core.street_section as t
where not exists (
    select 1 from core.street_section as o
    where o.id = t.id and o.region < t.region
);

-- Himmelsrichtung, in der ein Parkstreifen neben der Straße liegt. Die Richtung vom Anfang zum Ende der Netzkante
-- passt in Bögen, Schleifen und Ringen nicht überall: Läuft die Straße am Streifen um mehr als eine
-- Achteldrehung anders, zählt ihre Richtung dort.
create function core.strip_compass(
    edge geometry, side text, compass text, from_share double precision, to_share double precision
) returns text
language sql immutable parallel safe
set search_path = pg_catalog, public, pg_temp
as $$
    select case
        when d.here is null or cos(d.here - d.whole) >= cos(pi() / 4) then compass
        else (array['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'])[
            round(degrees(d.here) / 45 + case side when 'right' then 2 else 6 end)::integer % 8 + 1
        ]
    end
    from (
        select
            st_azimuth(st_startpoint(edge)::geography, st_endpoint(edge)::geography) as whole,
            st_azimuth(
                st_lineinterpolatepoint(edge, greatest(0, least(1, from_share)))::geography,
                st_lineinterpolatepoint(edge, greatest(0, least(1, to_share)))::geography
            ) as here
    ) as d
$$;

-- Angaben zu einem Abschnitt für das Fenster der Karte: ein Eintrag je Parkstreifen, dazu je einer für
-- Seiten ohne. Eine Funktion statt weiterer Views, denn dieselben Stellplätze stehen schon in api.segment.
create function api.street_section_details(section_id text default '')
returns table (
    compass text,
    is_median boolean,
    coverage_percent double precision,
    capacity integer,
    parking_rule text,
    fee text,
    fee_conditional text,
    restrictions text[],
    restrictions_temporary text[],
    restriction_conditional text,
    access_conditional text,
    maxstay text,
    maxstay_conditional text,
    way_ids bigint[],
    way_id bigint,
    area_id bigint,
    node_id bigint,
    edge_id text,
    highway text,
    length_m double precision
)
language sql stable security definer
set search_path = pg_catalog, public, pg_temp
as $$
    select
        -- Ändert sich die Richtung unterwegs, gibt es für eine Seite ohne Parkstreifen keine passende.
        case
            when
                n.segment_id is not null
                or not bool_or(c.compass is distinct from t.compass) over (partition by t.edge_id)
                then c.compass
        end as compass,
        t.is_median,
        t.coverage_percent,
        n.capacity,
        s.parking_rule,
        s.fee,
        s.fee_conditional,
        s.restrictions,
        s.restrictions_temporary,
        s.restriction_conditional,
        s.access_conditional,
        s.maxstay,
        s.maxstay_conditional,
        e.way_ids,
        s.way_id,
        s.area_id,
        s.node_id,
        t.edge_id,
        e.highway,
        -- Bei zwei Fahrbahnen zählt die Straße nur einmal.
        e.length_m / case when e.is_dual_carriageway then 2 else 1 end as length_m
    from core.street_section_side as t
    inner join core.network_edge as e on t.region = e.region and t.edge_id = e.id
    left join core.network_strip as n
        on t.region = n.region and t.edge_id = n.edge_id and t.side = n.side
    left join api.segment as s on n.segment_id = s.id
    cross join lateral
        core.strip_compass(e.geom, t.side, t.compass, n.start_m / e.length_m, n.end_m / e.length_m)
            as c (compass)
    where
        t.street_section_id = section_id
        and t.region = (select min(o.region) from core.street_section as o where o.id = section_id)
    order by t.id, n.start_m, n.segment_id
$$;

-- Straßenseite eines Parkstreifens als Himmelsrichtung. Reicht er über eine Kreuzung, gilt das längste Stück.
create function api.segment_side(segment text default '')
returns table (compass text, is_median boolean)
language sql stable security definer
set search_path = pg_catalog, public, pg_temp
as $$
    select
        core.strip_compass(e.geom, t.side, t.compass, n.start_m / e.length_m, n.end_m / e.length_m)
            as compass,
        t.is_median
    from core.network_strip as n
    inner join core.network_edge as e on n.region = e.region and n.edge_id = e.id
    -- Der Abschnitt ist durch die Kante schon bestimmt, erst mit ihm greift ein Index.
    inner join core.street_section_side as t
        on
            e.street_section_id = t.street_section_id
            and n.region = t.region
            and n.edge_id = t.edge_id
            and n.side = t.side
    where n.segment_id = case when segment ~ '^-?\d{1,18}$' then segment::bigint end
    order by n.length_m desc, t.region, t.id
    limit 1
$$;

-- Erscheinen als Beschreibung in der API und der Vorschau der Kacheln.
comment on view api.segment is 'Parkstreifen am Straßenrand mit Kapazität und Parkregeln';
comment on view api.space is 'Ein Punkt je Stellplatz am Straßenrand';
comment on view api.kerb_line is 'Alle Straßenseiten, auch ohne Parken oder ohne Angaben in OSM';
comment on view api.parking_area is 'Separat erfasste Parkflächen und Stellplätze an der Straße';
comment on view api.parking_lot is 'Parkplätze, Garagen und Parkhäuser abseits der Straße';
comment on view api.parking_entrance is 'Einfahrten von Tiefgaragen und Parkhäusern';
comment on view api.statistics is 'Kennzahlen je Region und Verwaltungsgebiet';
comment on view api.street is 'Straßen je Gebiet, für die Suche';
comment on function api.search_street is
'Straßen suchen, auch mit Ort: karl marx str britz';
comment on view api.region is 'Berechnete Regionen';
comment on view api.tag_issue is 'Auffällige OSM-Tags für die Datenpflege';

-- Beschreiben die Spalten in der API und im Export der Statistik.
comment on column api.statistics.id is
'Kennung: region/ und Name der Region oder relation/ und Nummer der OSM-Relation';
comment on column api.statistics.relation_id is
'OSM-Relation der Grenze, leer bei Regionen';
comment on column api.statistics.name is
'Name des Gebiets oder der Region';
comment on column api.statistics.admin_level is
'Verwaltungsebene laut OSM, in Berlin 9 für Bezirke und 10 für Ortsteile, leer bei Regionen';
comment on column api.statistics.regions is
'Regionen, in denen das Gebiet liegt';
comment on column api.statistics.area_km2 is
'Fläche in km², auch Wald und Wasser';
comment on column api.statistics.kerb_km is
'Länge der Straßenseiten in km, ohne Autobahnen, Schnellstraßen und Baustellen';
comment on column api.statistics.kerb_recorded_km is
'davon in OSM mit Angaben zum Parken';
comment on column api.statistics.coverage_percent is
'Anteil erfasster Straßenseiten in Prozent, leer ohne Straßen';
comment on column api.statistics.parking_km is
'Länge der Parkstreifen in km';
comment on column api.statistics.parking_km_without_capacity is
'davon ohne berechenbare Kapazität, sie fehlen in capacity';
comment on column api.statistics.capacity is
'Stellplätze am Straßenrand';
comment on column api.statistics.capacity_estimated is
'davon aus der Länge geschätzt, weil OSM keine Anzahl nennt';
comment on column api.statistics.capacity_public is
'davon öffentlich zugänglich';
comment on column api.statistics.capacity_free is
'davon ohne Gebühr und Parkzone, auch reservierte; ohne diese siehe capacity_rule_free';
comment on column api.statistics.capacity_paid is
'davon mit Gebühr, ohne Parkzone';
comment on column api.statistics.capacity_mixed is
'davon mit Parkschein oder Bewohnerausweis';
comment on column api.statistics.capacity_residents is
'davon nur für Bewohner';
comment on column api.statistics.capacity_management_unknown is
'davon ohne Angabe zur Gebühr oder nur mit einer Parkzone';
comment on column api.statistics.capacity_restricted is
'davon dauerhaft eingeschränkt, zum Beispiel Ladezone; zeitweise Regeln zählen nicht';
comment on column api.statistics.capacity_on_kerb is
'davon ganz oder halb auf dem Gehweg, laut OSM und nicht als Verstoß gezählt';
comment on column api.statistics.capacity_position_lane is
'Stellplätze am Straßenrand auf der Fahrbahn';
comment on column api.statistics.capacity_position_street_side is
'Stellplätze am Straßenrand in Parkbuchten';
comment on column api.statistics.capacity_position_half_on_kerb is
'Stellplätze am Straßenrand halb auf dem Gehweg';
comment on column api.statistics.capacity_position_on_kerb is
'Stellplätze am Straßenrand ganz auf dem Gehweg';
comment on column api.statistics.capacity_position_shoulder is
'Stellplätze am Straßenrand auf dem Seitenstreifen';
comment on column api.statistics.capacity_position_other is
'Stellplätze am Straßenrand mit anderer oder fehlender Lage';
comment on column api.statistics.capacity_orientation_parallel is
'Stellplätze am Straßenrand längs zur Straße';
comment on column api.statistics.capacity_orientation_diagonal is
'Stellplätze am Straßenrand schräg zur Straße';
comment on column api.statistics.capacity_orientation_perpendicular is
'Stellplätze am Straßenrand quer zur Straße';
comment on column api.statistics.capacity_orientation_unknown is
'Stellplätze am Straßenrand ohne Angabe zur Ausrichtung';
comment on column api.statistics.lot_capacity is
'Stellplätze abseits der Straße, kommen zu capacity hinzu';
comment on column api.statistics.lot_capacity_public is
'davon als öffentlich ausgewiesen, ohne Angabe zum Zugang zählen sie nicht dazu';
comment on column api.statistics.lot_capacity_estimated is
'davon geschätzt, meist aus der Fläche';
comment on column api.statistics.open_cells is
'Kacheln, die noch auf eine Berechnung warten; über 0 sind die Zahlen vorläufig';
comment on column api.statistics.calculated_at is
'Zeitpunkt der Berechnung, nicht der Stand der OSM-Daten';
comment on column api.statistics.is_comparable is
'Genug Straßenseiten erfasst, um das Gebiet mit anderen zu vergleichen';
comment on column api.statistics.kerb_parking_km is
'Teil von kerb_km, an dem Parken am Straßenrand erfasst ist';
comment on column api.statistics.kerb_no_parking_km is
'Teil von kerb_km, an dem laut OSM nicht geparkt wird';
comment on column api.statistics.kerb_separate_km is
'Teil von kerb_km, dessen Parkplätze in OSM als eigene Flächen eingezeichnet sind';
comment on column api.statistics.kerb_unknown_km is
'Teil von kerb_km ohne Angaben zum Parken';
comment on column api.statistics.capacity_disabled is
'Behindertenparkplätze am Straßenrand, dauerhaft';
comment on column api.statistics.capacity_disabled_private is
'davon für eine bestimmte Person';
comment on column api.statistics.capacity_loading is
'Stellplätze in dauerhaften Ladezonen am Straßenrand';
comment on column api.statistics.capacity_charging is
'Stellplätze am Straßenrand nur zum Laden von Elektrofahrzeugen, dauerhaft';
comment on column api.statistics.capacity_car_sharing is
'Stellplätze am Straßenrand nur für Carsharing, dauerhaft';
comment on column api.statistics.capacity_restricted_temporary is
'Stellplätze am Straßenrand, die nur zu bestimmten Zeiten eingeschränkt sind; nicht in capacity_restricted enthalten';
comment on column api.statistics.capacity_loading_temporary is
'Stellplätze am Straßenrand, die nur zu bestimmten Zeiten Ladezone sind';
comment on column api.statistics.capacity_area_m2 is
'Fläche der Stellplätze am Straßenrand in m², geschätzt aus Ausrichtung und üblichen Maßen';
comment on column api.statistics.osm_timestamp is
'Stand der OSM-Daten, leer wenn unbekannt';
comment on column api.statistics.capacity_rule_free is
'Stellplätze am Straßenrand, kostenlos für alle';
comment on column api.statistics.capacity_rule_paid is
'Stellplätze am Straßenrand, mit Gebühr';
comment on column api.statistics.capacity_rule_mixed is
'Stellplätze am Straßenrand, mit Parkschein oder Bewohnerausweis';
comment on column api.statistics.capacity_rule_residents is
'Stellplätze am Straßenrand, nur für Bewohner';
comment on column api.statistics.capacity_rule_reserved is
'Stellplätze am Straßenrand, reserviert, zum Beispiel zum Laden, oder mit Halteverbot';
comment on column api.statistics.capacity_rule_unknown is
'Stellplätze am Straßenrand, ohne eindeutige Angabe zur Gebühr';

-- Alte Schnittstelle: Namen, Spalten und Typen wie auf dem bisherigen Kartenserver (ADR 0021).
-- `numeric` ist Absicht, denn solche Werte kommen in Kacheln als Text an.
-- Zu kurze Stücke haben hier keine Kapazität statt 0, sonst zeichnet sie der Atlas.
create view processing.parking_segments as
select
    s.id,
    'W'::char(1) as osm_type,
    s.way_id as osm_id,
    s.side,
    s.highway,
    s.name as highway_name,
    s.operator_type,
    trim_scale(s.width_m::numeric(6, 2)) as highway_width_proc,
    trim_scale(s.lane_width_m::numeric(6, 2)) as highway_width_proc_effective,
    s.surface,
    s.position,
    s.orientation,
    s.capacity_tagged::double precision as capacity_osm,
    case when s.capacity_tagged is not null then 'OSM' end as source_capacity_osm,
    nullif(s.capacity, 0)::double precision as capacity,
    case when s.capacity_source like 'tag%' then 'OSM' else s.capacity_source end as "source:capacity",
    null::numeric as width,
    trim_scale(s.offset_m::numeric(6, 2)) as "offset",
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
from core.segment as s
union all
-- Seiten ohne Parken. Die Nummern liegen im freien Platz vor dem ersten Segment eines Ways.
select
    (k.way_id * 8 + (k.side = 'right')::integer) * 1000,
    'W'::char(1),
    k.way_id,
    k.side,
    k.highway,
    k.name,
    k.operator_type,
    trim_scale(k.width_m::numeric(6, 2)),
    null,
    k.surface,
    k.position,
    k.orientation,
    null,
    null,
    null,
    null,
    null,
    trim_scale(k.offset_m::numeric(6, 2)),
    k.length_m,
    null,
    case k.status when 'no_parking' then 'no_parking' else 'data_missing' end,
    null,
    null,
    k.gap_geom
from core.kerb_line as k
where k.gap_geom is not null;

create view processing.parking_segments_label as
select
    s.id,
    'W'::char(1) as osm_type,
    s.way_id as osm_id,
    s.side,
    s.highway,
    s.name as highway_name,
    s.operator_type,
    trim_scale(s.width_m::numeric(6, 2)) as highway_width_proc,
    trim_scale(s.lane_width_m::numeric(6, 2)) as highway_width_proc_effective,
    s.surface,
    s.position,
    s.orientation,
    s.capacity_tagged::double precision as capacity_osm,
    case when s.capacity_tagged is not null then 'OSM' end as source_capacity_osm,
    nullif(s.capacity, 0)::double precision as capacity,
    case when s.capacity_source like 'tag%' then 'OSM' else s.capacity_source end as "source:capacity",
    null::numeric as width,
    trim_scale(s.offset_m::numeric(6, 2)) as "offset",
    s.length_m as length,
    s.length_m / nullif(s.capacity, 0) as length_per_capacity,
    degrees(
        st_azimuth(
            st_transform(st_startpoint(s.geom), 3857), st_transform(st_endpoint(s.geom), 3857)
        )
    ) - 90 as angle,
    s.label_geom as geom
from core.segment as s
where s.capacity > 0;

create view processing.parking_spaces as
select
    p.id,
    p.way_id as osm_id,
    p.side,
    s.highway,
    s.name as highway_name,
    trim_scale(s.width_m::numeric(6, 2)) as highway_width_proc,
    trim_scale(s.lane_width_m::numeric(6, 2)) as highway_width_proc_effective,
    s.surface,
    p.orientation,
    p.position,
    s.capacity::double precision as capacity,
    case when s.capacity_source like 'tag%' then 'OSM' else s.capacity_source end as source_capacity,
    p.angle_deg as angle,
    p.geom
from api.space as p
inner join api.segment as s on p.segment_id = s.id;

create view processing.parking_lanes as
select
    id,
    'W'::char(1) as osm_type,
    way_id as osm_id,
    side,
    highway,
    name as "highway:name",
    operator_type,
    trim_scale(width_m::numeric(6, 2)) as "highway:width_proc",
    surface,
    position,
    orientation,
    capacity_tagged as capacity_osm,
    trim_scale(offset_m::numeric(6, 2)) as "offset",
    geom
from core.kerb_line;

create view processing.parking_poly as
select
    l.id * 2 as id,
    l.osm_type::char(1) as osm_type,
    l.osm_id,
    case l.kind when 'space' then 'parking_space' else 'parking' end as amenity,
    l.access,
    l.disabled,
    l.capacity::numeric as capacity,
    case l.kind
        when 'multi_storey' then 'multi-storey'
        when 'garage' then 'garage_boxes'
        when 'carport' then 'carports'
        when 'space' then null
        else l.kind
    end as parking,
    case when l.kind in ('garage', 'carport') then l.kind end as building,
    null::text as surface,
    l.operator_type,
    null::text as parking_orientation,
    l.area_m2::real as area,
    case when l.capacity_source in ('spaces', 'tag_estimated') then 'tag' else l.capacity_source end
        as capacity_source,
    l.access_type as parking_access_type,
    l.geom
from core.parking_lot as l
where l.osm_type != 'N'
union all
select
    a.id * 2 + 1,
    a.osm_type::char(1),
    a.osm_id,
    'parking',
    a.access,
    a.disabled,
    a.capacity::numeric,
    a.position,
    null,
    null,
    null,
    a.orientation,
    st_area(a.geom::geography)::real,
    case a.capacity_source when 'tag_estimated' then 'tag' else a.capacity_source end
        as capacity_source,
    a.access_type,
    a.geom
from api.parking_area as a
where a.osm_type != 'N';

create view processing.boundaries_stats as
select
    relation_id::integer as id,
    name,
    admin_level::numeric as admin_level,
    round(area_km2::numeric, 2) as area_sqkm,
    round(road_street_side_km::numeric, 1) as street_side_km,
    round(road_lane_km::numeric, 1) as lane_km,
    round(road_on_kerb_km::numeric, 1) as on_kerb_km,
    round(road_half_on_kerb_km::numeric, 1) as half_on_kerb_km,
    round(road_unknown_km::numeric, 1) as d_other_km,
    round(
        (
            road_street_side_km + road_lane_km + road_on_kerb_km + road_half_on_kerb_km
            + road_unknown_km
        )::numeric,
        1
    ) as sum_km,
    round(road_km::numeric, 1) as length_wo_dual_carriageway,
    round(coverage_percent::numeric, 1) as done_percent,
    geom
from core.statistics
-- Mehr Ebenen kannte der alte Server nicht, und die Karte des Atlas legt sie sonst übereinander.
where admin_level in ('4', '9', '10') and relation_id is not null;

-- Gesperrte Flächen für die Prüfansicht des Atlas. `buffer_highways` ruft er ab, zeigt es aber
-- nicht; fehlen darf der Name nicht, sonst scheitert der gemeinsame Abruf aller Layer.
create view processing.buffer_driveways as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'driveway';

create view processing.buffer_kerb_intersections as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'junction';

create view processing.buffer_pedestrian_crossings as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'crossing';

create view processing.buffer_pt_bus as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'stop' and kind != 'tram';

create view processing.buffer_pt_tram as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'stop' and kind = 'tram';

create view processing.buffer_ramps as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'obstacle' and kind = 'loading_ramp';

create view processing.buffer_amenity_parking_points as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'obstacle' and kind = 'two_wheeler';

create view processing.buffer_amenity_parking_poly as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'parking_area';

create view processing.buffer_obstacle as
select
    strip_id as id,
    geom
from core.cutout
where reason = 'obstacle' and kind not in ('loading_ramp', 'two_wheeler');

create view processing.buffer_highways as
select
    strip_id as id,
    geom
from core.cutout
where false;

-- Leserolle für Kartendienste (setup.sql): sieht nur die Ausgaben, kann nichts ändern.
grant usage on schema api, processing to parkraum_reader;
grant select on all tables in schema api, processing to parkraum_reader;

-- Straßennetz, die Beschreibungen stehen auch im GeoPackage der Downloads.
comment on table core.street_section is 'Straßen von Kreuzung zu Kreuzung, beide Fahrbahnen und Seiten zusammen';
comment on column core.street_section.id is
'Dauerhafte Kennung aus den OSM-Knoten beider Kreuzungen und dem Straßennamen';
comment on column core.street_section.name is
'Name der Straße';
comment on column core.street_section.highway is
'Straßentyp aus OSM, bei mehreren der mit der größten Länge';
comment on column core.street_section.is_highway_mixed is
'Der Straßentyp wechselt innerhalb des Abschnitts';
comment on column core.street_section.from_street is
'Straßen an der Kreuzung am Anfang';
comment on column core.street_section.to_street is
'Straßen an der Kreuzung am Ende';
comment on column core.street_section.from_junction_id is
'Kreuzung am Anfang, siehe junction_id der Knoten';
comment on column core.street_section.to_junction_id is
'Kreuzung am Ende, siehe junction_id der Knoten';
comment on column core.street_section.from_geom is
'Lage der Kreuzung am Anfang, WGS 84';
comment on column core.street_section.to_geom is
'Lage der Kreuzung am Ende, WGS 84';
comment on column core.street_section.is_dual_carriageway is
'Straße mit zwei getrennten Richtungsfahrbahnen';
comment on column core.street_section.length_m is
'Länge, bei zwei Fahrbahnen deren Mittel';
comment on column core.street_section.coverage_percent is
'Anteil der Straßenseiten mit Angaben zum Parken in Prozent, leer wo keine zu erwarten sind';
comment on column core.street_section.parking_m is
'Länge der Parkstreifen auf allen Seiten';
comment on column core.street_section.capacity_per_100_m is
'Stellplätze je 100 m Straße, alle Seiten zusammen';
comment on column core.street_section.capacity_median is
'davon am Mittelstreifen, nur bei zwei Fahrbahnen';
comment on column core.street_section.capacity is
'Stellplätze an der Straße';
comment on column core.street_section.capacity_estimated is
'davon aus der Länge berechnet';
comment on column core.street_section.capacity_on_kerb is
'davon ganz oder halb auf dem Gehweg';
comment on column core.street_section.capacity_rule_free is
'davon kostenlos';
comment on column core.street_section.capacity_rule_paid is
'davon mit Parkschein';
comment on column core.street_section.capacity_rule_mixed is
'davon mit Parkschein oder Bewohnerausweis';
comment on column core.street_section.capacity_rule_residents is
'davon nur für Bewohner';
comment on column core.street_section.capacity_rule_reserved is
'davon reserviert oder im Halteverbot';
comment on column core.street_section.capacity_rule_unknown is
'davon ohne bekannte Regelung';
comment on column core.street_section.capacity_unrestricted is
'davon jederzeit ohne Einschränkung in OSM';
comment on column core.street_section.capacity_restricted_temporary is
'davon nur zu bestimmten Zeiten eingeschränkt';
comment on column core.street_section.capacity_loading is
'davon dauerhaft Ladezone';
comment on column core.street_section.capacity_loading_temporary is
'davon nur zu bestimmten Zeiten Ladezone';
comment on column core.street_section.calculated_at is
'Zeitpunkt der Berechnung, nicht der Stand der OSM-Daten';
comment on table core.street_section_side is 'Straßenseiten der Abschnitte, bei zwei Fahrbahnen je Fahrbahn zwei';
comment on column core.street_section_side.id is
'Dauerhafte Kennung: Kante und L oder R, gesehen vom Knoten mit der kleineren Nummer';
comment on column core.street_section_side.street_section_id is
'Straßenabschnitt';
comment on column core.street_section_side.edge_id is
'Netzkante';
comment on column core.street_section_side.side is
'Seite in Richtung der Netzkante: left oder right';
comment on column core.street_section_side.compass is
'Himmelsrichtung, in der die Seite liegt, zum Beispiel NE; leer bei Ringen';
comment on column core.street_section_side.is_median is
'Seite am Mittelstreifen';
comment on column core.street_section_side.from_street is
'Straßen am Anfang der Linie, die Straße liegt links von ihr';
comment on column core.street_section_side.to_street is
'Straßen am Ende der Linie';
comment on column core.street_section_side.length_m is
'Länge der Netzkante';
comment on column core.street_section_side.coverage_percent is
'Anteil der Seite mit Angaben zum Parken in Prozent, leer wo keine zu erwarten sind';
comment on column core.street_section_side.parking_m is
'Länge der Parkstreifen';
comment on column core.street_section_side.no_parking_m is
'Länge, auf der laut OSM nicht geparkt werden darf';
comment on column core.street_section_side.capacity is
'Stellplätze an der Straße';
comment on column core.street_section_side.capacity_estimated is
'davon aus der Länge berechnet';
comment on column core.street_section_side.capacity_on_kerb is
'davon ganz oder halb auf dem Gehweg';
comment on column core.street_section_side.capacity_rule_free is
'davon kostenlos';
comment on column core.street_section_side.capacity_rule_paid is
'davon mit Parkschein';
comment on column core.street_section_side.capacity_rule_mixed is
'davon mit Parkschein oder Bewohnerausweis';
comment on column core.street_section_side.capacity_rule_residents is
'davon nur für Bewohner';
comment on column core.street_section_side.capacity_rule_reserved is
'davon reserviert oder im Halteverbot';
comment on column core.street_section_side.capacity_rule_unknown is
'davon ohne bekannte Regelung';
comment on column core.street_section_side.capacity_unrestricted is
'davon jederzeit ohne Einschränkung in OSM';
comment on column core.street_section_side.capacity_restricted_temporary is
'davon nur zu bestimmten Zeiten eingeschränkt';
comment on column core.street_section_side.capacity_loading is
'davon dauerhaft Ladezone';
comment on column core.street_section_side.capacity_loading_temporary is
'davon nur zu bestimmten Zeiten Ladezone';
comment on table core.network_edge is 'Kanten des Straßennetzes, Richtungsfahrbahnen getrennt';
comment on column core.network_edge.id is
'Dauerhafte Kennung aus den OSM-Knoten beider Enden und dem Straßennamen';
comment on column core.network_edge.street_section_id is
'Straßenabschnitt, leer bei Kreuzungsstücken';
comment on column core.network_edge.name is
'Name der Straße';
comment on column core.network_edge.highway is
'Straßentyp aus OSM';
comment on column core.network_edge.from_node_id is
'Knoten am Anfang der Linie';
comment on column core.network_edge.to_node_id is
'Knoten am Ende der Linie';
comment on column core.network_edge.from_street is
'Straßen an der Kreuzung am Anfang';
comment on column core.network_edge.to_street is
'Straßen an der Kreuzung am Ende';
comment on column core.network_edge.is_oneway is
'Einbahnrichtung, die Linie zeigt dann in Fahrtrichtung';
comment on column core.network_edge.is_dual_carriageway is
'Eine von zwei getrennten Richtungsfahrbahnen';
comment on column core.network_edge.is_connector is
'Kurzes Stück im Inneren einer Kreuzung, ohne Stellplätze';
comment on column core.network_edge.length_m is
'Länge';
comment on column core.network_edge.capacity is
'Stellplätze an der Straße';
comment on column core.network_edge.capacity_left is
'davon links in Richtung der Linie';
comment on column core.network_edge.capacity_right is
'davon rechts in Richtung der Linie';
comment on column core.network_edge.lane_width_min_m is
'Schmalste freie Fahrgasse neben Parkstreifen, leer ohne Parkstreifen';
comment on column core.network_edge.way_ids is
'OSM-Ways der Kante in Richtung der Linie';
comment on table core.network_node is 'Knoten des Straßennetzes';
comment on column core.network_node.id is
'OSM-Knoten';
comment on column core.network_node.junction_id is
'Kleinster OSM-Knoten der Kreuzung, gleich für alle ihre Knoten';
comment on column core.network_node.kind is
'junction (Kreuzung), end (Straßenende) oder change (Wechsel von Name, Straßentyp oder Einbahnrichtung)';
comment on column core.network_node.arms is
'Zahl der Straßen, die hier zusammentreffen';
comment on table core.network_strip is 'Parkstreifen, an Kreuzungen geteilt, mit ihrer Lage auf der Netzkante';
comment on column core.network_strip.edge_id is
'Netzkante';
comment on column core.network_strip.segment_id is
'Parkstreifen in api.segment, dort stehen alle Angaben aus OSM';
comment on column core.network_strip.side is
'Seite in Richtung der Netzkante: left oder right';
comment on column core.network_strip.start_m is
'Beginn auf der Netzkante, gemessen ab ihrem Anfang';
comment on column core.network_strip.end_m is
'Ende auf der Netzkante, gemessen ab ihrem Anfang';
comment on column core.network_strip.length_m is
'Länge des Streifens in diesem Abschnitt';
comment on column core.network_strip.capacity is
'Stellplätze, leer wenn nicht berechenbar';
comment on column api.segment.capacity_source is
'tag (Zahl aus OSM), tag_estimated (Schätzung aus OSM) oder estimated (berechnet)';
comment on column api.segment.position is
'Wo geparkt wird, zum Beispiel lane (Fahrbahn) oder on_kerb (Gehweg)';
comment on column api.segment.orientation is
'Ausrichtung: parallel, diagonal oder perpendicular';
comment on column api.segment.management is
'Bewirtschaftung: free, paid, mixed, residents oder unknown';
comment on column api.segment.restrictions is
'Dauerhafte Einschränkungen';
comment on column api.segment.restrictions_temporary is
'Einschränkungen, die nur zu bestimmten Zeiten gelten';
comment on column api.segment.access_type is
'Für wen der Platz gedacht ist';
comment on column api.segment.parking_rule is
'Wie management, aber reserved für Plätze, die nicht allen offenstehen';
comment on column api.segment.lane_width_m is
'Freie Fahrgasse der Straße neben den Parkstreifen';
comment on column api.segment.is_remnant is
'Reststück, auf das kein Fahrzeug passt';
comment on view api.street_section is
'Vorläufig: Straßen von Kreuzung zu Kreuzung mit allen Stellplätzen beider Seiten. Nicht mit segment oder space addieren, es sind dieselben Plätze';
comment on function api.street_section_details is
'Vorläufig: Straßenseiten und Parkstreifen eines Abschnitts aus street_section, mit den OSM-Objekten dahinter';
comment on function api.segment_side is
'Straßenseite eines Parkstreifens als Himmelsrichtung, vorläufig';

-- Der View übernimmt die Beschreibung seiner Spalten aus der Tabelle.
do $$
declare
    found record;
begin
    for found in
        select
            v.attname as column_name,
            col_description(t.attrelid, t.attnum) as meaning
        from pg_attribute as v
        inner join pg_attribute as t
            on t.attname = regexp_replace(v.attname, '_(lon|lat)$', '_geom')
        where
            v.attrelid = 'api.street_section'::regclass
            and v.attnum > 0
            and t.attrelid = 'core.street_section'::regclass
    loop
        execute format(
            'comment on column api.street_section.%I is %L', found.column_name, found.meaning
        );
    end loop;
end
$$;
