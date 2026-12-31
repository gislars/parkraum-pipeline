-- Stellt alles neu in die Warteschlange, was die von osm2pgsql gemeldeten Kacheln
-- betrifft: auch benachbarte Straßen und Flächen, die in anderen Kacheln beginnen, und
-- Ways, mit denen sich diese Straßen einen Parkstreifen teilen.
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

-- Flächen auf der Fahrbahn verschieben den Bordstein der ganzen Straße, auch weit weg von ihnen
-- (010_road.sql). Mit einer solchen Straße ist deshalb auch ihr Umfeld betroffen.
source as (
    select geom from box
    union all
    select r.geom
    from osm.road as r
    where
        r.way_id in (
            select near.way_id
            from box as b
            cross join param as p
            inner join osm.road as near
                on st_dwithin(near.geom, b.geom, meta.web_meters(p.context_m, b.geom))
            inner join osm.parking_side as ps
                on near.way_id = ps.way_id and ps.status = 'separate'
        )
    union all
    -- Welche von übereinanderliegenden Parkflächen zählt, entscheidet sich an der ganzen Fläche.
    select a.geom
    from box as b
    inner join osm.parking_area as a on st_intersects(a.geom, b.geom)
    where
        a.osm_type != 'N'
        and exists (
            select 1 from osm.parking_area as o
            where
                o.osm_type != 'N'
                and st_intersects(o.geom, a.geom)
                and (o.osm_type, o.osm_id) != (a.osm_type, a.osm_id)
        )
),

nearby_road as (
    select distinct r.way_id
    from source as b
    cross join param as p
    inner join osm.road as r on st_dwithin(r.geom, b.geom, meta.web_meters(p.context_m, b.geom))
),

affected_road as (
    select r.geom
    from osm.road as r
    where
        r.way_id in (select n.way_id from nearby_road as n)
        or r.way_id in (
            select c.way_id
            from param as p
            cross join
                meta.strip_chain(
                    (select array_agg(n.way_id) from nearby_road as n),
                    p.street_max_capacity,
                    p.straight_min_cosine
                ) as c
        )
),

unit as (
    select r.geom
    from affected_road as r
    union all
    select a.geom
    from osm.parking_area as a
    where
        (a.osm_type, a.osm_id) in (
            select
                n.osm_type,
                n.osm_id
            from source as b
            cross join param as p
            inner join osm.parking_area as n
                on st_dwithin(n.geom, b.geom, meta.web_meters(p.context_m, b.geom))
        )
    union all
    -- Auch Parkplätze, deren Schätzung von den Parkstreifen dieser Straßen abhängt. Jeden nur
    -- einmal betrachten, denn oft liegen viele der Straßen in seiner Nähe.
    select l.geom
    from osm.parking_lot as l
    where
        (l.osm_type, l.osm_id) in (
            select
                n.osm_type,
                n.osm_id
            from (
                select geom from source
                union all
                select geom from affected_road
            ) as b
            cross join param as p
            inner join osm.parking_lot as n
                on st_dwithin(n.geom, b.geom, meta.web_meters(p.context_m, b.geom))
        )
    union all
    select e.geom
    from box as b
    inner join osm.parking_entrance as e on st_intersects(e.geom, b.geom)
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
