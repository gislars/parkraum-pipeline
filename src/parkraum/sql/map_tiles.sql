-- Kacheln der Karte mit Umrissen aus `changed_shape`, von Zoom 0 bis 15. Höhere Zoomstufen richten
-- sich nach der Kachel in Zoom 15, in der sie liegen.
--
-- Feines Raster aus 16 mal 16 Feldern je Kachel in Zoom 15. Ein Meter Zugabe, weil PostGIS beim
-- Suchen die Umrisse etwas größer rundet.
with field as (
    select distinct
        x.x,
        y.y
    from changed_shape as s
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
