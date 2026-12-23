-- Stellt alles neu in die Warteschlange, was die von osm2pgsql gemeldeten Kacheln
-- betrifft: auch benachbarte Straßen und Flächen, die in anderen Kacheln beginnen.
with changed as (
    delete from osm.expired returning x, y
),

box as (
    select distinct
        x,
        y,
        st_tileenvelope(15, x, y) as geom
    from changed
),

unit as (
    select r.geom
    from box as b
    cross join param as p
    inner join osm.road as r on st_dwithin(r.geom, b.geom, meta.web_meters(p.context_m, b.geom))
    union all
    select a.geom
    from box as b
    cross join param as p
    inner join osm.parking_area as a
        on st_dwithin(a.geom, b.geom, meta.web_meters(p.context_m, b.geom))
),

affected as (
    select
        meta.cell_x(u.geom) as x,
        meta.cell_y(u.geom) as y,
        bool_or(
            exists (
                select 1 from meta.region_part as p
                where st_intersects(p.geom, u.geom)
            )
        ) as is_wanted
    from unit as u
    group by meta.cell_x(u.geom), meta.cell_y(u.geom)
    union all
    -- Auch die Kachel selbst, falls dort etwas gelöscht wurde.
    select
        x,
        y,
        false
    from box
)

insert into meta.cell (x, y, priority, queued_at)
select
    a.x,
    a.y,
    0,
    clock_timestamp()
from affected as a
where
    a.is_wanted
    or exists (
        select 1 from meta.cell as c
        where c.x = a.x and c.y = a.y
    )
group by a.x, a.y
order by a.x, a.y
on conflict (x, y) do update
    set priority = 0, queued_at = excluded.queued_at, error = null;
