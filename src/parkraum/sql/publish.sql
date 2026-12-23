-- Tauscht das Ergebnis dieser Kacheln aus. Läuft in einer Transaktion: Leser sehen
-- entweder den alten oder den neuen Stand.
delete from core.kerb_line as t using cell as c
where t.cell_x = c.x and t.cell_y = c.y;
delete from core.segment as t using cell as c
where t.cell_x = c.x and t.cell_y = c.y;
delete from core.space as t using cell as c
where t.cell_x = c.x and t.cell_y = c.y;
delete from core.cutout as t using cell as c
where t.cell_x = c.x and t.cell_y = c.y;
delete from core.tag_issue as t using cell as c
where t.cell_x = c.x and t.cell_y = c.y;

-- Beginnt ein Objekt jetzt in einer anderen Kachel, liegt sein altes Ergebnis noch dort.
delete from core.kerb_line as t using input_road as i
where t.way_id = i.way_id and i.is_output;
delete from core.segment as t using strip as s
where t.strip_id = s.id;
delete from core.space as t using strip as s
where t.strip_id = s.id;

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
        offset_m,
        geom
    )
select
    s.id,
    t.cell_x,
    t.cell_y,
    s.strip_id,
    t.kerb_line_id,
    t.area_id,
    k.way_id,
    k.side,
    r.highway,
    r.name,
    r.surface,
    r.operator_type,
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
    k.offset_m,
    st_transform(s.geom, 4326)
from segment as s
inner join strip as t on s.strip_id = t.id
inner join kerb_line as k on t.kerb_line_id = k.id
inner join road as r on k.way_id = r.way_id;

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
inner join strip as t on s.strip_id = t.id;

insert into
    core.cutout (
        cell_x,
        cell_y,
        strip_id,
        reason,
        geom
    )
select
    t.cell_x,
    t.cell_y,
    c.strip_id,
    c.reason,
    st_transform(c.geom, 4326)
from cutout as c
inner join strip as t on c.strip_id = t.id;

with object as (
    select
        way_id as osm_key,
        cell_x,
        cell_y
    from input_road
    where is_output
    union
    select
        area_id,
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
    on abs(o.osm_key) = i.osm_id and i.osm_type = case when o.osm_key < 0 then 'R' else 'W' end
union all
select
    a.cell_x,
    a.cell_y,
    case when a.area_id < 0 then 'R' else 'W' end,
    abs(a.area_id),
    null,
    'area_without_road',
    'keine Straße in der Nähe der Parkfläche'
from parking_area as a
where
    a.is_output
    and not exists (
        select 1 from area_anchor as n
        where n.area_id = a.area_id
    );

update meta.cell as m
set queued_at = null, processed_at = clock_timestamp(), error = null
from cell as c
where m.x = c.x and m.y = c.y;
