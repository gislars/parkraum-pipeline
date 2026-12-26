-- Erfasste Straßenseiten je Gebiet und Tag aus den Fassungen in `road_state` (ADR 0027).
-- `history_place` nennt die Gebiete, `history_day` die Tage. Eine Fassung gilt an den Tagen
-- `from_day` bis vor `to_day`.
create table history_part as
select
    s.id as place_id,
    st_subdivide(s.geom, 32) as geom
from core.statistics as s
inner join history_place as h on s.id = h.place_id;
create index on history_part using gist (geom);
analyze history_part;

-- Jede Seite zählt dort, wo sie liegt: Gebietsgrenzen verlaufen oft genau auf der Straße.
create table road_side as
select
    row_number() over () as id,
    r.from_day,
    r.to_day,
    s.state,
    st_length(r.geom::geography) / 1000 as km,
    st_project(m.middle::geography, p.side_offset_m, m.heading + s.turn)::geometry as geom
from road_state as r
cross join history_param as p
cross join
    lateral (
        select
            st_lineinterpolatepoint(r.geom, 0.5) as middle,
            coalesce(
                st_azimuth(
                    st_lineinterpolatepoint(r.geom, 0.49)::geography,
                    st_lineinterpolatepoint(r.geom, 0.51)::geography
                ), 0
            ) as heading
    ) as m
cross join
    lateral (values (r.left_state, -pi() / 2), (r.right_state, pi() / 2)) as s (state, turn)
where s.state is not null;
analyze road_side;

insert into meta.history (place_id, day, none_km, old_km, new_km)
-- Eine Seite auf der Kante zweier Stücke käme doppelt vor, deshalb `distinct`.
with place_side as materialized (
    select distinct
        p.place_id,
        s.id
    from road_side as s
    inner join history_part as p on st_intersects(p.geom, s.geom)
),

-- Jede Fassung zählt ab ihrem ersten Tag dazu und ab dem Ende wieder ab. Das spart, sie für
-- jeden Tag einzeln zu zählen.
change as (
    select
        p.place_id,
        c.day,
        s.state,
        sum(c.sign * s.km) as km
    from place_side as p
    inner join road_side as s on p.id = s.id
    cross join lateral (values (s.from_day, 1), (s.to_day, -1)) as c (day, sign)
    where c.day is not null
    group by p.place_id, c.day, s.state
),

total as (
    select
        h.place_id,
        d.day,
        coalesce(sum(c.km) filter (where c.state = 'none'), 0) as none_km,
        coalesce(sum(c.km) filter (where c.state = 'old'), 0) as old_km,
        coalesce(sum(c.km) filter (where c.state = 'new'), 0) as new_km
    from history_place as h
    cross join history_day as d
    left join change as c on h.place_id = c.place_id and d.day >= c.day
    group by h.place_id, d.day
)

select
    place_id,
    day,
    -- Rundungsreste könnten knapp unter 0 liegen.
    greatest(round(none_km::numeric, 3), 0) as none_km,
    greatest(round(old_km::numeric, 3), 0) as old_km,
    greatest(round(new_km::numeric, 3), 0) as new_km
from total
on conflict (place_id, day) do update
    set none_km = excluded.none_km, old_km = excluded.old_km, new_km = excluded.new_km;
