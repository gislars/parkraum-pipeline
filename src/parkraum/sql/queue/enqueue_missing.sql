-- Kacheln aller Objekte in den Regionen, die noch nicht berechnet werden.
insert into meta.cell (x, y, priority, queued_at)
select distinct
    unit.x,
    unit.y,
    1,
    clock_timestamp()
from (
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
) as unit
on conflict (x, y) do nothing;
