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
    geom geometry (geometry, 4326) not null
);
create index on core.cutout using gist (geom);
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
    -- vereinheitlichter Name, dahinter Gebiet und Regionen
    search_text text not null,
    -- Länge ihrer Straßenseiten, damit kurze Reste jenseits einer Grenze hinten stehen
    kerb_m double precision not null,
    geom geometry (multilinestring, 4326) not null
);
create index on core.street using gist (geom);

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
    lane_width_m,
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

-- Dieselbe Fläche sperrt oft mehrere Streifen, hier steht sie nur einmal.
create view api.cutout as
select
    reason,
    kind,
    string_agg(distinct name, ', ' order by name) as streets,
    geom
from core.cutout
group by reason, kind, geom;

create view api.tag_issue as
select
    osm_type,
    osm_id,
    side,
    code,
    detail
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
    case s.capacity_source when 'tag' then 'OSM' else s.capacity_source end as "source:capacity",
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
    case s.capacity_source when 'tag' then 'OSM' else s.capacity_source end as "source:capacity",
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
    case s.capacity_source when 'tag' then 'OSM' else s.capacity_source end as source_capacity,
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
    case l.capacity_source when 'spaces' then 'tag' else l.capacity_source end as capacity_source,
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
    a.capacity_source,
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
