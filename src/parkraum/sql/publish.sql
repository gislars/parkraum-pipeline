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

with gone as (
    delete from core.tag_issue as t using cell as c
    where t.cell_x = c.x and t.cell_y = c.y
    returning t.*
)

insert into old_row (source, id, hash, area_id, geom)
select
    'tag_issue',
    osm_id,
    hash_record(gone),
    null,
    geom
from gone;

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
where r.is_output and not k.is_driveway;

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
    k.id as kerb_line_id,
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
inner join kerb_line as beside on t.kerb_line_id = beside.id
left join area_street as named on t.area_key = named.area_key and t.row_no = 1
inner join kerb_line as k on coalesce(named.kerb_line_id, t.kerb_line_id) = k.id
inner join road as r on k.way_id = r.way_id
cross join
    lateral (
        select
            st_lineinterpolatepoint(s.geom, 0.5) as middle,
            -- weg von der Straße
            st_azimuth(st_startpoint(s.geom), st_endpoint(s.geom))
            + case beside.side when 'left' then -pi() / 2 else pi() / 2 end as outward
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

insert into
    core.tag_issue (
        cell_x,
        cell_y,
        osm_type,
        osm_id,
        side,
        code,
        detail,
        geom
    )
select
    cell_x,
    cell_y,
    osm_type,
    osm_id,
    side,
    code,
    detail,
    geom
from tag_issue;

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
