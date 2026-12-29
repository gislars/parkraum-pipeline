-- Umrisse aller Objekte, die sich durch diese Veröffentlichung geändert haben. Welche Kacheln der
-- Karte das betrifft, sagt danach map_tiles.sql.
create table changed_shape as
with new_row as (
    select
        'kerb_line' as source,
        t.id,
        hash_record(t) as hash,
        null::bigint as area_id,
        t.geom
    from cell as c
    inner join core.kerb_line as t on c.x = t.cell_x and c.y = t.cell_y
    union all
    select
        'segment',
        t.id,
        hash_record(t),
        t.area_id,
        st_collect(t.geom, t.label_geom)
    from cell as c
    inner join core.segment as t on c.x = t.cell_x and c.y = t.cell_y
    union all
    select
        'space',
        t.id,
        hash_record(t),
        null,
        t.geom
    from cell as c
    inner join core.space as t on c.x = t.cell_x and c.y = t.cell_y
    union all
    select
        'cutout',
        t.strip_id,
        hash_record(t),
        null,
        st_collect(t.geom, t.trimmed_geom)
    from cell as c
    inner join core.cutout as t on c.x = t.cell_x and c.y = t.cell_y
    union all
    select
        'parking_area',
        t.id,
        hash_record(t),
        null,
        t.geom
    from cell as c
    inner join core.parking_area as t on c.x = t.cell_x and c.y = t.cell_y
    union all
    select
        'parking_lot',
        t.id,
        hash_record(t),
        null,
        t.geom
    from cell as c
    inner join core.parking_lot as t on c.x = t.cell_x and c.y = t.cell_y
    union all
    select
        'parking_entrance',
        t.id,
        hash_record(t),
        null,
        t.geom
    from cell as c
    inner join core.parking_entrance as t on c.x = t.cell_x and c.y = t.cell_y
    union all
    select
        'tag_issue',
        t.osm_id,
        hash_record(t),
        null,
        t.geom
    from cell as c
    inner join core.tag_issue as t on c.x = t.cell_x and c.y = t.cell_y
),

changed as (
    (
        select
            source,
            id,
            hash,
            area_id,
            geom
        from old_row
        where not exists (
            select 1 from new_row as n
            where n.source = old_row.source and n.id = old_row.id and n.hash = old_row.hash
        )
    )
    union all
    (
        select
            source,
            id,
            hash,
            area_id,
            geom
        from new_row
        where not exists (
            select 1 from old_row as o
            where o.source = new_row.source and o.id = new_row.id and o.hash = new_row.hash
        )
    )
)

select geom from changed
union all
-- Parkflächen zeigen die Kapazität ihrer Segmente.
select a.geom
from (
    select distinct area_id from changed
    where area_id is not null
) as c
inner join core.parking_area as a
    on a.id = meta.object_key(case when c.area_id < 0 then 'R' else 'W' end, abs(c.area_id));
