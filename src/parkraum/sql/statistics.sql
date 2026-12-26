-- Kennzahlen je Region und je Verwaltungsgebiet, das ganz in einer Region liegt (ADR 0020).
-- Läuft auf Abruf über das ganze Ergebnis, nicht je Kachel.
lock table core.statistics in share row exclusive mode;

create table place as
select
    'region/' || r.name as id,
    null::bigint as relation_id,
    r.name,
    null::text as admin_level,
    array[r.name] as regions,
    st_transform(r.geom, 4326) as geom
from meta.region as r
union all
select
    'relation/' || b.relation_id as id,
    b.relation_id,
    b.name,
    b.admin_level,
    c.regions,
    st_transform(b.geom, 4326) as geom
from osm.boundary as b
cross join param
cross join
    lateral (
        select array_agg(i.region order by i.region) as regions
        from (
            select p.region
            from meta.region_part as p
            where st_intersects(p.geom, b.geom)
            group by p.region
            having
                sum(st_area(st_intersection(p.geom, b.geom)))
                >= param.statistics_min_cover * st_area(b.geom)
        ) as i
    ) as c
where
    b.name is not null
    and c.regions is not null
    -- Am Rand eines Ausschnitts fehlen Teile der Grenze, ihre Fläche ist dann falsch.
    and not exists (
        select 1
        from osm.planet_osm_rels as r
        cross join jsonb_array_elements(r.members) as m (member)
        left join osm.planet_osm_ways as w on (m.member ->> 'ref')::bigint = w.id
        where r.id = b.relation_id and m.member ->> 'type' = 'W' and w.id is null
    );

-- Region und Stadt haben oft dieselbe Grenze, nur mit anderem Anfangspunkt. Solche Gebiete teilen
-- sich eine Fläche, damit jedes Objekt nur einmal zugeordnet wird.
alter table place add column area_id bigint;
update place
set area_id = area.area_id
from (
    select
        id,
        dense_rank() over (order by st_normalize(geom)) as area_id
    from place
) as area
where place.id = area.id;

-- In kleinen Stücken, damit große Grenzen schnell geprüft sind.
create table area_part as
select
    area_id,
    st_subdivide(geom, 32) as geom
from (
    select distinct on (area_id)
        area_id,
        geom
    from place
    order by area_id, id
) as area;
create index on area_part using gist (geom);
analyze area_part;

create table moment (calculated_at timestamptz, osm_timestamp timestamptz);
create table kerb_point (
    id bigint,
    way_id bigint,
    status text,
    position text,
    length_m double precision,
    geom geometry
);
create table segment_point (
    id bigint,
    length_m double precision,
    capacity integer,
    capacity_source text,
    access_type text,
    management text,
    parking_rule text,
    restrictions text[],
    restrictions_temporary text[],
    position text,
    orientation text,
    geom geometry
);
create table strip_space (segment_id bigint, total bigint, geom geometry);
create table lot_point (
    id bigint,
    capacity integer,
    access_type text,
    capacity_source text,
    geom geometry
);
create table open_cell (x integer, y integer, geom geometry);

-- Eine Anweisung, damit alle Zahlen vom selben Stand sind, auch wenn gleichzeitig Kacheln
-- berechnet werden. Danach wird `core` nicht mehr gelesen.
with moment_copy as (
    insert into moment (calculated_at, osm_timestamp)
    select
        statement_timestamp(),
        (
            select p.value::timestamptz
            from osm.osm2pgsql_properties as p
            where p.property = 'current_timestamp'
        )
),

kerb_copy as (
    insert into kerb_point (id, way_id, status, position, length_m, geom)
    select
        id,
        way_id,
        status,
        position,
        length_m,
        st_centroid(geom)
    from core.kerb_line
    where status != 'not_expected'
),

segment_copy as (
    insert into
        segment_point (
            id,
            length_m,
            capacity,
            capacity_source,
            access_type,
            management,
            parking_rule,
            restrictions,
            restrictions_temporary,
            position,
            orientation,
            geom
        )
    select
        id,
        length_m,
        capacity,
        capacity_source,
        access_type,
        management,
        core.parking_rule(management, restrictions),
        restrictions,
        restrictions_temporary,
        position,
        orientation,
        st_centroid(geom)
    from core.segment
),

lot_copy as (
    insert into lot_point (id, capacity, access_type, capacity_source, geom)
    select
        id,
        capacity,
        access_type,
        capacity_source,
        st_pointonsurface(geom)
    from core.parking_lot
),

cell_copy as (
    insert into open_cell (x, y, geom)
    select
        x,
        y,
        st_transform(st_tileenvelope(15, x, y), 4326)
    from meta.cell
    where queued_at is not null or error is not null
)

insert into strip_space (segment_id, total, geom)
select
    segment_id,
    count(*),
    st_collect(geom)
from core.space
group by segment_id;

create index on kerb_point using gist (geom);
create index on segment_point using gist (geom);
create index on strip_space using gist (geom);
create index on lot_point using gist (geom);
analyze kerb_point, segment_point, strip_space, lot_point, open_cell;

delete from core.statistics;

-- Ein Objekt auf der Kante zweier Stücke käme doppelt vor, deshalb `distinct`.
insert into
    core.statistics (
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
        road_km,
        road_lane_km,
        road_street_side_km,
        road_on_kerb_km,
        road_half_on_kerb_km,
        road_unknown_km,
        geom
    )
with area_kerb as (
    select distinct
        p.area_id,
        k.id,
        k.way_id,
        k.status,
        k.position,
        k.length_m
    from kerb_point as k
    inner join area_part as p on st_intersects(p.geom, k.geom)
),

area_segment as (
    select distinct
        p.area_id,
        s.id,
        s.length_m,
        s.capacity
    from segment_point as s
    inner join area_part as p on st_intersects(p.geom, s.geom)
),

area_lot as (
    select distinct
        p.area_id,
        l.id,
        l.capacity,
        l.access_type,
        l.capacity_source
    from lot_point as l
    inner join area_part as p on st_intersects(p.geom, l.geom)
),

-- Die Stellplätze eines Parkstreifens gemeinsam: Meist liegen alle im Inneren eines Stücks.
strip_part as materialized (
    select
        p.area_id,
        s.segment_id,
        s.total,
        s.geom,
        p.geom as part_geom,
        st_containsproperly(p.geom, s.geom) as is_inside
    from strip_space as s
    inner join area_part as p on p.geom && s.geom
),

area_space as (
    select
        area_id,
        segment_id,
        total
    from strip_part
    where is_inside
    union all
    -- Die übrigen Streifen Punkt für Punkt
    select
        s.area_id,
        s.segment_id,
        count(distinct d.path) as total
    from strip_part as s
    cross join lateral st_dump(s.geom) as d
    where not s.is_inside and st_intersects(s.part_geom, d.geom)
    group by s.area_id, s.segment_id
),

kerb as (
    select
        area_id,
        sum(length_m) / 1000 as kerb_km,
        sum(length_m) filter (where status != 'unknown') / 1000 as kerb_recorded_km,
        sum(length_m) filter (where status = 'parking') / 1000 as parking_km,
        sum(length_m) filter (where status = 'no_parking') / 1000 as no_parking_km,
        sum(length_m) filter (where status = 'separate') / 1000 as separate_km,
        sum(length_m) filter (where status = 'unknown') / 1000 as unknown_km
    from area_kerb
    group by area_id
),

-- Straßen nur einmal, auch wenn auf beiden Seiten gleich geparkt wird.
road_position as (
    select
        k.area_id,
        k.way_id,
        d.position,
        max(k.length_m) / 1000 as length_km
    from area_kerb as k
    cross join
        lateral (
            select
                case k.status
                    when 'separate' then 'street_side'
                    when 'unknown' then 'unknown'
                    when 'parking' then k.position
                end as position
        ) as d
    group by k.area_id, k.way_id, d.position
),

-- Mit fester Reihenfolge, sonst schwankt die letzte Stelle der Summen.
road as (
    select
        area_id,
        sum(length_km order by way_id) filter (where position = 'lane') as lane_km,
        sum(length_km order by way_id) filter (where position = 'street_side') as street_side_km,
        sum(length_km order by way_id) filter (where position = 'on_kerb') as on_kerb_km,
        sum(length_km order by way_id) filter (where position = 'half_on_kerb')
            as half_on_kerb_km,
        sum(length_km order by way_id) filter (where position = 'unknown') as unknown_km
    from road_position
    group by area_id
),

road_total as (
    select
        area_id,
        sum(length_km order by way_id) as total_km
    from (
        select
            area_id,
            way_id,
            max(length_km) as length_km
        from road_position
        group by area_id, way_id
    ) as way
    group by area_id
),

strip as (
    select
        area_id,
        sum(length_m) / 1000 as parking_km,
        sum(length_m) filter (where capacity is null) / 1000 as parking_km_without_capacity
    from area_segment
    group by area_id
),

space as (
    select
        a.area_id,
        sum(a.total) as total,
        sum(a.total) filter (where s.capacity_source = 'estimated') as estimated,
        sum(a.total) filter (where s.access_type = 'public') as is_public,
        sum(a.total) filter (where s.management = 'free') as free,
        sum(a.total) filter (where s.management = 'paid') as paid,
        sum(a.total) filter (where s.management = 'mixed') as mixed,
        sum(a.total) filter (where s.management = 'residents') as residents,
        sum(a.total) filter (where s.management = 'unknown') as management_unknown,
        sum(a.total) filter (where s.restrictions != '{}') as restricted,
        sum(a.total) filter (
            where s.restrictions = '{}' and s.restrictions_temporary != '{}'
        ) as restricted_temporary,
        sum(a.total) filter (
            where s.restrictions && array['disabled', 'disabled_private']
        ) as disabled,
        sum(a.total) filter (where 'disabled_private' = any(s.restrictions)) as disabled_private,
        sum(a.total) filter (where 'loading' = any(s.restrictions)) as loading,
        sum(a.total) filter (
            where 'loading' = any(s.restrictions_temporary) and 'loading' != all(s.restrictions)
        ) as loading_temporary,
        sum(a.total) filter (where 'charging' = any(s.restrictions)) as charging,
        sum(a.total) filter (where 'car_sharing' = any(s.restrictions)) as car_sharing,
        sum(a.total) filter (where s.parking_rule = 'free') as rule_free,
        sum(a.total) filter (where s.parking_rule = 'paid') as rule_paid,
        sum(a.total) filter (where s.parking_rule = 'mixed') as rule_mixed,
        sum(a.total) filter (where s.parking_rule = 'residents') as rule_residents,
        sum(a.total) filter (where s.parking_rule = 'reserved') as rule_reserved,
        sum(a.total) filter (where s.parking_rule = 'unknown') as rule_unknown,
        -- Rechteck je Stellplatz: Abstand der Fahrzeuge mal Breite des Streifens
        sum(a.total * v.spacing_m * w.width_m) as area_m2,
        sum(a.total) filter (where s.position in ('on_kerb', 'half_on_kerb')) as on_kerb,
        sum(a.total) filter (where s.position = 'lane') as position_lane,
        sum(a.total) filter (where s.position = 'street_side') as position_street_side,
        sum(a.total) filter (where s.position = 'half_on_kerb') as position_half_on_kerb,
        sum(a.total) filter (where s.position = 'on_kerb') as position_on_kerb,
        sum(a.total) filter (where s.position = 'shoulder') as position_shoulder,
        sum(
            a.total) filter (
            where s.position is null
            or s.position not in ('lane', 'street_side', 'half_on_kerb', 'on_kerb', 'shoulder')
        ) as position_other,
        sum(a.total) filter (where s.orientation = 'parallel') as orientation_parallel,
        sum(a.total) filter (where s.orientation = 'diagonal') as orientation_diagonal,
        sum(a.total) filter (where s.orientation = 'perpendicular') as orientation_perpendicular,
        sum(a.total) filter (where s.orientation is null) as orientation_unknown
    from area_space as a
    inner join segment_point as s on a.segment_id = s.id
    left join param_vehicle as v on s.orientation = v.orientation
    left join param_strip_width as w on s.orientation = w.orientation
    group by a.area_id
),

lot as (
    select
        area_id,
        sum(capacity) as total,
        sum(capacity) filter (where access_type = 'public') as is_public,
        sum(capacity) filter (where capacity_source = 'estimated') as estimated
    from area_lot
    group by area_id
),

open_total as (
    select
        p.area_id,
        count(distinct c.x::text || '/' || c.y::text) as total
    from open_cell as c
    inner join area_part as p on st_intersects(p.geom, c.geom)
    group by p.area_id
)

select
    place.id,
    place.relation_id,
    place.name,
    place.admin_level,
    place.regions,
    round((st_area(place.geom::geography) / 1000000)::numeric, 3) as area_km2,
    coalesce(round(kerb.kerb_km::numeric, 3), 0) as kerb_km,
    coalesce(round(kerb.kerb_recorded_km::numeric, 3), 0) as kerb_recorded_km,
    round((100 * coalesce(kerb.kerb_recorded_km, 0) / nullif(kerb.kerb_km, 0))::numeric, 1)
        as coverage_percent,
    coalesce(round(strip.parking_km::numeric, 3), 0) as parking_km,
    coalesce(round(strip.parking_km_without_capacity::numeric, 3), 0)
        as parking_km_without_capacity,
    coalesce(space.total, 0) as capacity,
    coalesce(space.estimated, 0) as capacity_estimated,
    coalesce(space.is_public, 0) as capacity_public,
    coalesce(space.free, 0) as capacity_free,
    coalesce(space.paid, 0) as capacity_paid,
    coalesce(space.mixed, 0) as capacity_mixed,
    coalesce(space.residents, 0) as capacity_residents,
    coalesce(space.management_unknown, 0) as capacity_management_unknown,
    coalesce(space.restricted, 0) as capacity_restricted,
    coalesce(space.on_kerb, 0) as capacity_on_kerb,
    coalesce(space.position_lane, 0) as capacity_position_lane,
    coalesce(space.position_street_side, 0) as capacity_position_street_side,
    coalesce(space.position_half_on_kerb, 0) as capacity_position_half_on_kerb,
    coalesce(space.position_on_kerb, 0) as capacity_position_on_kerb,
    coalesce(space.position_shoulder, 0) as capacity_position_shoulder,
    coalesce(space.position_other, 0) as capacity_position_other,
    coalesce(space.orientation_parallel, 0) as capacity_orientation_parallel,
    coalesce(space.orientation_diagonal, 0) as capacity_orientation_diagonal,
    coalesce(space.orientation_perpendicular, 0) as capacity_orientation_perpendicular,
    coalesce(space.orientation_unknown, 0) as capacity_orientation_unknown,
    coalesce(lot.total, 0) as lot_capacity,
    coalesce(lot.is_public, 0) as lot_capacity_public,
    coalesce(lot.estimated, 0) as lot_capacity_estimated,
    coalesce(open_total.total, 0) as open_cells,
    moment.calculated_at,
    coalesce(
        kerb.kerb_recorded_km / nullif(kerb.kerb_km, 0) >= param.statistics_min_coverage, false
    ) as is_comparable,
    coalesce(round(kerb.parking_km::numeric, 3), 0) as kerb_parking_km,
    coalesce(round(kerb.no_parking_km::numeric, 3), 0) as kerb_no_parking_km,
    coalesce(round(kerb.separate_km::numeric, 3), 0) as kerb_separate_km,
    coalesce(round(kerb.unknown_km::numeric, 3), 0) as kerb_unknown_km,
    coalesce(space.disabled, 0) as capacity_disabled,
    coalesce(space.disabled_private, 0) as capacity_disabled_private,
    coalesce(space.loading, 0) as capacity_loading,
    coalesce(space.charging, 0) as capacity_charging,
    coalesce(space.car_sharing, 0) as capacity_car_sharing,
    coalesce(space.restricted_temporary, 0) as capacity_restricted_temporary,
    coalesce(space.loading_temporary, 0) as capacity_loading_temporary,
    coalesce(round(space.area_m2::numeric), 0) as capacity_area_m2,
    moment.osm_timestamp,
    coalesce(space.rule_free, 0) as capacity_rule_free,
    coalesce(space.rule_paid, 0) as capacity_rule_paid,
    coalesce(space.rule_mixed, 0) as capacity_rule_mixed,
    coalesce(space.rule_residents, 0) as capacity_rule_residents,
    coalesce(space.rule_reserved, 0) as capacity_rule_reserved,
    coalesce(space.rule_unknown, 0) as capacity_rule_unknown,
    coalesce(road_total.total_km, 0) as road_km,
    coalesce(road.lane_km, 0) as road_lane_km,
    coalesce(road.street_side_km, 0) as road_street_side_km,
    coalesce(road.on_kerb_km, 0) as road_on_kerb_km,
    coalesce(road.half_on_kerb_km, 0) as road_half_on_kerb_km,
    coalesce(road.unknown_km, 0) as road_unknown_km,
    st_multi(place.geom) as geom
from place
cross join moment
cross join param
left join kerb on place.area_id = kerb.area_id
left join road on place.area_id = road.area_id
left join road_total on place.area_id = road_total.area_id
left join strip on place.area_id = strip.area_id
left join space on place.area_id = space.area_id
left join lot on place.area_id = lot.area_id
left join open_total on place.area_id = open_total.area_id;
