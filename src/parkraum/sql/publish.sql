-- Tauscht das Ergebnis dieser Kacheln aus. Läuft in einer Transaktion: Leser sehen
-- entweder den alten oder den neuen Stand. Die alten Zeilen bleiben zum Vergleich in `old_row`,
-- daraus ergeben sich die geänderten Kacheln der Karte (changed_tiles.sql).
create table old_row (
    source text not null,
    id bigint not null,
    hash integer not null,
    area_id bigint,
    geom geometry
);

with gone as (
    delete from core.kerb_line as t using cell as c
    where t.cell_x = c.x and t.cell_y = c.y
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'kerb_line',
    id,
    hash_record(gone),
    null,
    geom
from gone;

with gone as (
    delete from core.segment as t using cell as c
    where t.cell_x = c.x and t.cell_y = c.y
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'segment',
    id,
    hash_record(gone),
    area_id,
    st_collect(geom, label_geom)
from gone;

with gone as (
    delete from core.space as t using cell as c
    where t.cell_x = c.x and t.cell_y = c.y
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'space',
    id,
    hash_record(gone),
    null,
    geom
from gone;

with gone as (
    delete from core.cutout as t using cell as c
    where t.cell_x = c.x and t.cell_y = c.y
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'cutout',
    strip_id,
    hash_record(gone),
    null,
    st_collect(geom, trimmed_geom)
from gone;

with gone as (
    delete from core.parking_area as t using cell as c
    where t.cell_x = c.x and t.cell_y = c.y
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'parking_area',
    id,
    hash_record(gone),
    null,
    geom
from gone;

with gone as (
    delete from core.parking_lot as t using cell as c
    where t.cell_x = c.x and t.cell_y = c.y
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'parking_lot',
    id,
    hash_record(gone),
    null,
    geom
from gone;

with gone as (
    delete from core.parking_entrance as t using cell as c
    where t.cell_x = c.x and t.cell_y = c.y
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'parking_entrance',
    id,
    hash_record(gone),
    null,
    geom
from gone;
delete from core.tag_issue as t using cell as c
where t.cell_x = c.x and t.cell_y = c.y;

-- Beginnt ein Objekt jetzt in einer anderen Kachel, liegt sein altes Ergebnis noch dort.
with gone as (
    delete from core.kerb_line as t using input_road as i
    where t.way_id = i.way_id and i.is_output
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'kerb_line',
    id,
    hash_record(gone),
    null,
    geom
from gone;

with gone as (
    delete from core.segment as t using strip as s
    where t.strip_id = s.id and s.is_output
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'segment',
    id,
    hash_record(gone),
    area_id,
    st_collect(geom, label_geom)
from gone;

with gone as (
    delete from core.space as t using strip as s
    where t.strip_id = s.id and s.is_output
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'space',
    id,
    hash_record(gone),
    null,
    geom
from gone;

with gone as (
    delete from core.parking_area as t using input_area as i
    where t.osm_type = i.osm_type and t.osm_id = i.osm_id and i.is_output
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'parking_area',
    id,
    hash_record(gone),
    null,
    geom
from gone;

with gone as (
    delete from core.parking_lot as t using input_lot as i
    where t.osm_type = i.osm_type and t.osm_id = i.osm_id and i.is_output
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'parking_lot',
    id,
    hash_record(gone),
    null,
    geom
from gone;

with gone as (
    delete from core.parking_entrance as t using input_entrance as i
    where t.id = i.node_id
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'parking_entrance',
    id,
    hash_record(gone),
    null,
    geom
from gone;

insert into
    core.kerb_line (
        id,
        cell_x,
        cell_y,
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
        gap_geom,
        geom
    )
select
    k.id,
    r.cell_x,
    r.cell_y,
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
    st_length(k.geom),
    -- Ein durchgehender Strich, denn wenige Linien bestehen aus mehreren Stücken.
    case
        when k.status in ('no_parking', 'unknown')
            then st_transform(st_linefrommultipoint(st_points(k.geom)), 4326)
    end,
    st_transform(k.geom, 4326)
from kerb_line as k
inner join road as r on k.way_id = r.way_id
where r.is_output;

insert into
    core.segment (
        id,
        cell_x,
        cell_y,
        strip_id,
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
        capacity_tagged,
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
        is_remnant,
        offset_m,
        lane_width_m,
        label_geom,
        geom
    )
select
    s.id,
    t.cell_x,
    t.cell_y,
    s.strip_id,
    t.kerb_line_id,
    t.area_id,
    t.node_id,
    k.way_id,
    k.side,
    r.highway,
    r.name,
    r.surface,
    -- Eine Parkfläche kann einen anderen Betreiber haben als die Straße.
    coalesce(t.operator_type, r.operator_type),
    r.width_m,
    t.position,
    t.orientation,
    s.length_m,
    s.capacity,
    s.capacity_source,
    t.capacity_tagged,
    t.disabled,
    t.fee,
    t.fee_conditional,
    t.access,
    t.zone,
    t.maxstay,
    t.restriction,
    t.restriction_conditional,
    t.access_conditional,
    t.maxstay_conditional,
    t.management,
    t.restrictions,
    t.restrictions_temporary,
    t.access_type,
    t.is_staggered,
    s.is_remnant,
    k.offset_m,
    greatest(r.width_m - r.strips_m, 0),
    st_transform(
        st_translate(
            label.middle,
            p.label_offset_m * sin(label.outward),
            p.label_offset_m * cos(label.outward)
        ),
        4326
    ),
    st_transform(s.geom, 4326)
from segment as s
cross join param as p
inner join strip as t on s.strip_id = t.id
inner join kerb_line as k on t.kerb_line_id = k.id
inner join road as r on k.way_id = r.way_id
cross join
    lateral (
        select
            st_lineinterpolatepoint(s.geom, 0.5) as middle,
            -- weg von der Straße
            st_azimuth(st_startpoint(s.geom), st_endpoint(s.geom))
            + case k.side when 'left' then -pi() / 2 else pi() / 2 end as outward
    ) as label
where t.is_output;

insert into
    core.space (
        id,
        cell_x,
        cell_y,
        strip_id,
        segment_id,
        angle_deg,
        geom
    )
select
    p.id,
    t.cell_x,
    t.cell_y,
    s.strip_id,
    p.segment_id,
    p.angle_deg,
    st_transform(p.geom, 4326)
from space as p
inner join segment as s on p.segment_id = s.id
inner join strip as t on s.strip_id = t.id
where t.is_output;

insert into
    core.cutout (
        cell_x,
        cell_y,
        strip_id,
        reason,
        kind,
        name,
        geom,
        trimmed_geom
    )
select
    t.cell_x,
    t.cell_y,
    c.strip_id,
    c.reason,
    c.kind,
    r.name,
    st_transform(c.geom, 4326),
    case
        when st_length(removed.geom) > 0
            then st_transform(st_buffer(removed.geom, p.cutout_width_m / 2, 'endcap=flat'), 4326)
    end
from cutout as c
cross join param as p
inner join strip as t on c.strip_id = t.id
cross join lateral st_intersection(t.geom, c.geom) as removed (geom)
inner join kerb_line as k on t.kerb_line_id = k.id
inner join road as r on k.way_id = r.way_id
where t.is_output;

with object as (
    select
        'W' as osm_type,
        way_id as osm_id,
        cell_x,
        cell_y
    from input_road
    where is_output
    union
    select
        osm_type,
        osm_id,
        cell_x,
        cell_y
    from input_area
    where is_output
)

insert into
    core.tag_issue (
        cell_x,
        cell_y,
        osm_type,
        osm_id,
        side,
        code,
        detail
    )
select
    o.cell_x,
    o.cell_y,
    i.osm_type,
    i.osm_id,
    i.side,
    i.code,
    i.detail
from object as o
inner join osm.tag_issue as i
    on o.osm_type = i.osm_type and o.osm_id = i.osm_id
union all
select
    o.cell_x,
    o.cell_y,
    o.osm_type,
    o.osm_id,
    tagged.side,
    'capacity_unusable',
    'capacity=' || tagged.capacity || ' ist unplausibel hoch, Kapazität geschätzt'
from object as o
cross join param as p
cross join
    lateral (
        select
            ps.side,
            ps.capacity
        from osm.parking_side as ps
        where o.osm_type = 'W' and ps.way_id = o.osm_id and ps.status = 'parking'
        union all
        select
            null,
            a.capacity
        from osm.parking_area as a
        where a.osm_type = o.osm_type and a.osm_id = o.osm_id
    ) as tagged
where tagged.capacity > p.street_max_capacity
union all
select
    a.cell_x,
    a.cell_y,
    a.osm_type,
    a.osm_id,
    null,
    'area_without_road',
    'keine Straße in der Nähe der Parkfläche'
from parking_area as a
where
    a.is_output
    and not exists (
        select 1 from area_anchor as n
        where n.area_key = a.area_key
    )
union all
select
    a.cell_x,
    a.cell_y,
    a.osm_type,
    a.osm_id,
    null,
    'area_beyond_width',
    'parking=lane, aber laut width=' || trim_scale(r.width_m::numeric(6, 2))
    || ' neben der Fahrbahn von Way ' || r.way_id
from parking_area as a
cross join param as p
inner join area_anchor as n on a.area_key = n.area_key and n.row_no = 1
inner join kerb_line as k on n.kerb_line_id = k.id
inner join road as r on k.way_id = r.way_id
cross join
    lateral (
        select st_union(st_buffer(along.geom, abs(beside.offset_m))) as geom
        from kerb_line as beside
        inner join road as along on beside.way_id = along.way_id
        where
            beside.id = k.id
            or beside.id in (
                select ak.kerb_line_id from area_kerb as ak
                where ak.area_key = a.area_key
            )
    ) as carriageway
where
    a.is_output
    and not a.is_point
    and a.position = 'lane'
    and r.is_width_tagged
    -- Ragt sie nur teilweise hinaus, ist oft bloß die Linie der Straße ungenau.
    and st_area(st_difference(a.geom_local, carriageway.geom))
    >= p.area_beyond_share * st_area(a.geom_local)
union all
select
    r.cell_x,
    r.cell_y,
    'N',
    s.node_id,
    null,
    'stop_without_side',
    'Haltestelle auf der Straßenlinie, kein Bahnsteig in der Nähe'
from stop_place as s
inner join road as r on s.way_id = r.way_id
where s.is_output and s.kind != 'tram' and coalesce(s.turn, 0) = 0
union all
select
    r.cell_x,
    r.cell_y,
    'W',
    r.way_id,
    null,
    'lane_too_narrow',
    'beidseitiges Parken lässt laut width nur '
    || replace(greatest(r.width_m - r.strips_m, 0)::numeric(4, 1)::text, '.', ',')
    || ' m Fahrgasse frei'
from road as r
cross join param as p
where
    r.is_output
    and r.is_width_tagged
    and r.strips_m > 0
    and r.width_m - r.strips_m < p.min_lane_m
    and (
        select count(*) from kerb_line as k
        where k.way_id = r.way_id and k.status = 'parking' and not k.is_staggered
    ) = 2
union all
select
    r.cell_x,
    r.cell_y,
    s.osm_type,
    s.osm_id,
    null,
    'car_sharing_without_space',
    'Carsharing-Station am Parkstreifen, kein Carsharing-Platz in der Nähe erfasst'
from input_car_sharing as s
cross join param as p
cross join lateral st_transform(s.geom, p.srid) as local (geom)
cross join
    lateral (
        select k.way_id
        from kerb_line as k
        where k.status = 'parking' and st_dwithin(k.geom, local.geom, p.point_reach_m)
        order by st_distance(k.geom, local.geom), k.id
        limit 1
    ) as near
inner join road as r on near.way_id = r.way_id
where r.is_output
union all
select
    s.cell_x,
    s.cell_y,
    'N',
    c.node_id,
    null,
    'charging_without_space',
    'Ladesäule am Parkstreifen, kein Ladeplatz in der Nähe erfasst'
from charging_station as c
inner join strip as s on c.parent_id = s.id
where s.is_output
union all
select
    r.cell_x,
    r.cell_y,
    'W',
    k.way_id,
    k.side,
    'separate_without_area',
    case
        when beside.is_lot
            then 'parking=separate, aber in der Nähe ist nur ein Parkplatz erfasst'
        else 'parking=separate, aber in der Nähe ist keine Parkfläche erfasst'
    end
from kerb_line as k
inner join road as r on k.way_id = r.way_id
cross join param as p
cross join
    lateral (
        select count(*) > 0 as is_lot
        from input_separate_lot as l
        where
            l.way_id = k.way_id
            and st_dwithin(st_transform(l.geom, p.srid), k.geom, p.area_reach_m)
    ) as beside
where
    r.is_output
    and k.status = 'separate'
    -- An der Zufahrt eines Parkplatzes sind dessen Stellplätze gemeint.
    and not (r.is_service and beside.is_lot)
    and not exists (
        select 1 from separate_area as a
        where a.kerb_line_id = k.id
    )
    -- Ein kurzes Stück einer geteilten Straße hat oft keine eigene Fläche.
    and not exists (
        select 1 from kerb_link as l
        inner join separate_area as a on l.next_id = a.kerb_line_id
        where l.kerb_line_id = k.id and st_dwithin(a.geom, k.geom, p.separate_gap_m)
    )
union all
select
    r.cell_x,
    r.cell_y,
    'W',
    k.way_id,
    k.side,
    'parking_on_lot',
    case
        when recorded.has_capacity
            then 'Parken am Weg, aber der Parkplatz hat schon eine Kapazität'
        else 'Parken am Weg, aber die Stellplätze sind schon einzeln erfasst'
    end
from kerb_line as k
inner join road as r on k.way_id = r.way_id
inner join kerb_line as facing on k.way_id = facing.way_id and k.side != facing.side
cross join param as p
cross join
    lateral (
        select bool_or(l.kind = 'surface') as has_capacity
        from input_recorded_lot as l
        cross join lateral st_transform(l.geom, p.srid) as local (geom)
        where
            l.way_id = k.way_id
            and (
                l.kind = 'surface'
                -- Einzelne Stellplätze gelten für die Seite, an der sie liegen.
                or st_dwithin(local.geom, k.geom, p.area_reach_m)
                and st_distance(local.geom, k.geom) < st_distance(local.geom, facing.geom)
            )
    ) as recorded
where r.is_output and k.status = 'parking' and recorded.has_capacity is not null;

insert into
    core.parking_area (
        id,
        cell_x,
        cell_y,
        osm_type,
        osm_id,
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
        access_conditional,
        maxstay_conditional,
        disabled,
        management,
        restrictions,
        restrictions_temporary,
        access_type,
        geom
    )
select
    area_key,
    cell_x,
    cell_y,
    osm_type,
    osm_id,
    position,
    orientation,
    capacity,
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
    st_transform(geom_local, 4326)
from parking_area
where is_output;

insert into
    core.parking_lot (
        id,
        cell_x,
        cell_y,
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
    )
select
    meta.object_key(l.osm_type, l.osm_id),
    i.cell_x,
    i.cell_y,
    l.osm_type,
    l.osm_id,
    l.kind,
    l.name,
    l.operator_type,
    l.levels,
    c.area_m2,
    c.capacity,
    c.capacity_source,
    l.fee,
    l.fee_conditional,
    l.access,
    l.zone,
    l.maxstay,
    l.restriction,
    l.restriction_conditional,
    l.access_conditional,
    l.maxstay_conditional,
    l.disabled,
    l.management,
    l.restrictions,
    l.restrictions_temporary,
    l.access_type,
    st_transform(l.geom, 4326)
from lot as c
inner join input_lot as i on c.osm_type = i.osm_type and c.osm_id = i.osm_id
inner join osm.parking_lot as l on c.osm_type = l.osm_type and c.osm_id = l.osm_id;

insert into
    core.parking_entrance (
        id,
        cell_x,
        cell_y,
        kind,
        capacity_tagged,
        access,
        access_type,
        geom
    )
select
    e.node_id,
    i.cell_x,
    i.cell_y,
    e.kind,
    e.capacity,
    e.access,
    e.access_type,
    st_transform(e.geom, 4326)
from input_entrance as i
inner join osm.parking_entrance as e on i.node_id = e.node_id;

update meta.cell as m
set queued_at = null, processed_at = clock_timestamp(), error = null
from cell as c
where m.x = c.x and m.y = c.y;
