-- Kacheln aller Objekte in den Regionen, die noch nicht berechnet werden.
insert into meta.cell (x, y, priority, queued_at)
select
    unit.x,
    unit.y,
    1,
    clock_timestamp()
from meta.wanted_cell() as unit
on conflict (x, y) do nothing;
