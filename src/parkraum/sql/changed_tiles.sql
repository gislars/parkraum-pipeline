-- Kacheln der Karte, deren Inhalt sich durch diese Veröffentlichung geändert hat, von Zoom 0
-- bis 15. Höhere Zoomstufen richten sich nach der Kachel in Zoom 15, in der sie liegen.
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
),

shape as (
    select geom from changed
    union all
    -- Parkflächen zeigen die Kapazität ihrer Segmente.
    select a.geom
    from (
        select distinct area_id from changed
        where area_id is not null
    ) as c
    inner join core.parking_area as a
        on a.id = meta.object_key(case when c.area_id < 0 then 'R' else 'W' end, abs(c.area_id))
),

-- Feines Raster aus 16 mal 16 Feldern je Kachel in Zoom 15. Ein Meter Zugabe, weil PostGIS beim
-- Suchen die Umrisse etwas größer rundet.
field as (
    select distinct
        x.x,
        y.y
    from shape as s
    cross join lateral st_expand(st_transform(st_envelope(s.geom), 3857), 1) as web (geom)
    cross join
        lateral generate_series(
            floor((st_xmin(web.geom) + 20037508.342789244) / 76.43702828517625)::integer,
            floor((st_xmax(web.geom) + 20037508.342789244) / 76.43702828517625)::integer
        ) as x (x)
    cross join lateral generate_series(
        floor((20037508.342789244 - st_ymax(web.geom)) / 76.43702828517625)::integer,
        floor((20037508.342789244 - st_ymin(web.geom)) / 76.43702828517625)::integer
    ) as y (y)
)

-- Der Kachelserver liefert um jede Kachel einen Rand von einem Sechzehntel ihrer Breite mit.
select distinct
    z.z,
    x.x,
    y.y
from field as f
cross join generate_series(0, 15) as z (z)
cross join
    lateral (
        values ((f.x - (1 << (15 - z.z))) >> (19 - z.z)), ((f.x + (1 << (15 - z.z))) >> (19 - z.z))
    ) as x (x)
cross join
    lateral (
        values ((f.y - (1 << (15 - z.z))) >> (19 - z.z)), ((f.y + (1 << (15 - z.z))) >> (19 - z.z))
    ) as y (y)
where x.x between 0 and (1 << z.z) - 1 and y.y between 0 and (1 << z.z) - 1
