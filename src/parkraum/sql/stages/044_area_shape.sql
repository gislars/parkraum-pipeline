-- Wo eingezeichnete Parkflächen für ein Fahrzeug zu schmal sind: Einschnitte und spitze Enden
-- (ADR 0038). Dafür wird jeder Umriss am Parkstreifen gerade gezogen: x läuft den Streifen
-- entlang, y quer dazu.
create table area_flat as
with corner as (
    select
        s.id as strip_id,
        v.path,
        at.m + ahead.x as x,
        ahead.y
    from strip as s
    inner join parking_area as a on s.area_key = a.area_key
    cross join lateral st_length(s.geom) as whole (m)
    -- An Bögen folgen auch lange Kanten dem Streifen, an geraden genügen ihre Ecken.
    cross join
        lateral st_dumppoints(
            case
                when st_npoints(s.geom) > 2 then st_segmentize(st_exteriorring(a.geom_local), 1)
                else st_exteriorring(a.geom_local)
            end
        ) as v
    cross join
        lateral (
            select st_linelocatepoint(s.geom, v.geom) * whole.m as m
        ) as at
    cross join
        lateral (
            select
                st_lineinterpolatepoint(s.geom, at.m / whole.m) as geom,
                st_azimuth(
                    st_lineinterpolatepoint(s.geom, greatest(at.m / whole.m - 0.001, 0)),
                    st_lineinterpolatepoint(s.geom, least(at.m / whole.m + 0.001, 1))
                ) as azimuth
        ) as foot
    cross join
        lateral (
            select
                st_x(v.geom) - st_x(foot.geom) as dx,
                st_y(v.geom) - st_y(foot.geom) as dy
        ) as away
    cross join
        lateral (
            select
                away.dx * sin(foot.azimuth) + away.dy * cos(foot.azimuth) as x,
                away.dy * sin(foot.azimuth) - away.dx * cos(foot.azimuth) as y
        ) as ahead
    where
        not a.is_point
        and geometrytype(a.geom_local) = 'POLYGON'
        and geometrytype(s.geom) = 'LINESTRING'
),

outline as (
    select
        strip_id,
        -- Punkte auf geraden Kanten kosten nur Zeit.
        st_simplify(st_makepolygon(st_makeline(st_makepoint(x, y) order by path)), 0.02) as geom
    from corner
    group by strip_id
)

select
    strip_id,
    geom,
    st_xmin(geom) as from_m,
    st_xmax(geom) as to_m,
    st_ymin(geom) as low_m,
    st_ymax(geom) as high_m
from outline
where st_isvalid(geom) and st_area(geom) > 0;

-- Übliche Tiefe der Fläche. Fehlt dem Rechteck um sie herum weniger als der kleinste Einschnitt,
-- ist sie überall gleich tief.
create table area_shape as
select
    f.strip_id,
    f.geom,
    f.from_m,
    f.to_m,
    case when whole.is_even then f.high_m - f.low_m else usual.depth_m end as depth_m,
    -- Tiefe so weit hinter dem Anfang und vor dem Ende, dass ein spitzes Ende zählen würde
    case when whole.is_even then f.high_m - f.low_m else usual.end_depth_m end as end_depth_m,
    -- Ein Einschnitt fehlt der Fläche gegenüber ihrer konvexen Hülle.
    not whole.is_even
    and st_area(st_convexhull(f.geom)) - st_area(f.geom)
    >= p.area_gap_min_m * (1 - p.area_notch_share) * usual.depth_m as may_have_notch
from area_flat as f
cross join param as p
cross join
    lateral (
        select
            (f.to_m - f.from_m) * (f.high_m - f.low_m) - st_area(f.geom)
            < p.area_gap_min_m * (1 - p.area_notch_share) * (f.high_m - f.low_m) as is_even
    ) as whole
-- Schräge der Fläche: um so viel rückt sie je Meter Tiefe zur Seite. Zurückgeschoben ist ein
-- Parallelogramm ein Rechteck, sonst träfen bei kurzen Flächen fast alle Messstellen nur die
-- schrägen Enden. Am kürzesten wird die Fläche mit der Schräge einer Kante ihrer Hülle, außer sie
-- ist schräger als area_slant_max. Beweis in ADR 0038.
left join
    lateral (
        select
            side.slant,
            moved.from_m,
            moved.to_m
        from (
            select 0 as slant
            union all
            select
                (st_x(st_endpoint(d.geom)) - st_x(st_startpoint(d.geom)))
                / nullif(st_y(st_endpoint(d.geom)) - st_y(st_startpoint(d.geom)), 0)
            from st_dumpsegments(st_exteriorring(st_convexhull(f.geom))) as d
        ) as side
        cross join
            lateral (
                select
                    min(st_x(v.geom) - side.slant * st_y(v.geom)) as from_m,
                    max(st_x(v.geom) - side.slant * st_y(v.geom)) as to_m
                from st_dumppoints(st_convexhull(f.geom)) as v
            ) as moved
        where
            side.slant = 0
            or (
                abs(side.slant) <= p.area_slant_max
                and moved.to_m - moved.from_m
                < (1 - p.area_slant_min_gain) * (f.to_m - f.from_m)
            )
        order by moved.to_m - moved.from_m, abs(side.slant), side.slant
        limit 1
    ) as upright
    on not whole.is_even
-- An 20 Stellen gemessen: Obere Kanten zählen dort plus, untere minus. Der 60-%-Wert hängt nicht an
-- Einschnitten und spitzen Enden.
left join
    lateral (
        select
            percentile_cont(0.6) within group (order by abs(chord.length_m))
            filter (where not chord.is_end) as depth_m,
            coalesce(min(abs(chord.length_m)) filter (where chord.is_end), 0) as end_depth_m
        from (
            select
                place.is_end,
                sum(
                    sign(moved.x1 - moved.x2)
                    * (
                        edge.y1
                        + (edge.y2 - edge.y1) * (place.x - moved.x1) / (moved.x2 - moved.x1)
                    )
                ) as length_m
            from (
                select
                    st_x(v.geom) as x1,
                    st_y(v.geom) as y1,
                    lead(st_x(v.geom)) over (order by v.path) as x2,
                    lead(st_y(v.geom)) over (order by v.path) as y2
                from st_dumppoints(st_exteriorring(f.geom)) as v
            ) as edge
            cross join (
                select
                    false as is_end,
                    upright.slant,
                    upright.from_m + (upright.to_m - upright.from_m) * (n.i - 0.5) / 20 as x
                from generate_series(1, 20) as n (i)
                union all
                -- Spitze Enden liegen am Bordstein, dort bleibt die Schräge.
                values
                    (true, 0, f.from_m + p.area_gap_min_m),
                    (true, 0, f.to_m - p.area_gap_min_m)
            ) as place
            cross join
                lateral (
                    select
                        edge.x1 - place.slant * edge.y1 as x1,
                        edge.x2 - place.slant * edge.y2 as x2
                ) as moved
            where (moved.x1 > place.x) != (moved.x2 > place.x)
            group by place.is_end, place.x
        ) as chord
    ) as usual
    on not whole.is_even;

alter table area_shape add primary key (strip_id);
analyze area_shape (strip_id, may_have_notch);

-- Tief genug ist die Fläche, wo etwas übrig bleibt, wenn alles wegfällt, was weniger als die nötige
-- Tiefe über einer ihrer Kanten liegt. Das gilt auch bei schrägen Einschnitten.
create table area_gap as
with needed as (
    select
        a.strip_id,
        n.kind,
        a.geom,
        a.from_m,
        a.to_m,
        n.depth_m
    from area_shape as a
    inner join strip as s on a.strip_id = s.id
    inner join param_vehicle as v on s.orientation = v.orientation
    cross join param as p
    cross join
        lateral (
            values
                ('notch', least(p.area_notch_share * a.depth_m, v.depth_m)),
                ('pointed_end', p.area_end_share * least(a.depth_m, v.depth_m))
        ) as n (kind, depth_m)
    where
        case n.kind
            when 'notch' then a.may_have_notch
            -- Beim Schrägparken gehören schräge Enden dazu, ihre Länge regelt ADR 0035.
            else s.orientation != 'diagonal' and a.end_depth_m < n.depth_m
        end
),

deep as (
    select
        n.strip_id,
        n.kind,
        n.from_m,
        n.to_m,
        range_agg(numrange(st_xmin(d.geom)::numeric, st_xmax(d.geom)::numeric)) as places
    from needed as n
    cross join
        lateral (
            select st_union(band.geom) as geom
            from st_dumpsegments(st_exteriorring(n.geom)) as edge
            cross join
                lateral st_convexhull(
                    st_collect(edge.geom, st_translate(edge.geom, 0, n.depth_m))
                ) as band (geom)
            where st_dimension(band.geom) = 2
        ) as above_edges
    cross join lateral st_dump(st_difference(n.geom, above_edges.geom)) as d
    group by n.strip_id, n.kind, n.from_m, n.to_m
),

-- Bei zwei Reihen reicht jede nur so weit wie ihre Hälfte der Fläche, gemessen in deren Mitte.
-- Zählt beim Schrägparken nur die Kante an der Straße, stimmen die Enden schon (ADR 0035).
own_half as (
    select
        f.strip_id,
        st_length(s.geom) as strip_m,
        st_xmin(middle.geom) as from_m,
        st_xmax(middle.geom) as to_m
    from area_flat as f
    inner join strip as s on f.strip_id = s.id
    cross join
        lateral (
            select
                case
                    when abs(f.low_m) <= abs(f.high_m) then f.low_m + (f.high_m - f.low_m) / 4
                    else f.high_m - (f.high_m - f.low_m) / 4
                end as y
        ) as own
    cross join
        lateral st_intersection(
            f.geom, st_makeline(st_makepoint(f.from_m, own.y), st_makepoint(f.to_m, own.y))
        ) as middle (geom)
    where
        exists (
            select 1 from strip as o
            where o.area_key = s.area_key and o.row_no != s.row_no
        )
        and not exists (
            select 1 from area_edge as e
            where e.area_key = s.area_key and e.row_no = s.row_no
        )
),

gap as (
    select
        d.strip_id,
        d.kind,
        lag(upper(r.place)) over (partition by d.strip_id order by r.place) as from_m,
        lower(r.place) as to_m
    from deep as d
    cross join lateral unnest(d.places) as r (place)
    where d.kind = 'notch'
    union all
    select
        d.strip_id,
        d.kind,
        side.from_m,
        side.to_m
    from deep as d
    cross join
        lateral (
            values (d.from_m, lower(d.places)::float), (upper(d.places)::float, d.to_m)
        ) as side (from_m, to_m)
    where d.kind = 'pointed_end'
    union all
    select
        o.strip_id,
        'pointed_end',
        side.from_m,
        side.to_m
    from own_half as o
    cross join
        lateral (
            values (0, o.from_m), (o.to_m, o.strip_m)
        ) as side (from_m, to_m)
),

-- Nur was auf dem Streifen liegt, geht von ihm ab.
cut as (
    select
        g.strip_id,
        g.kind,
        s.geom,
        st_length(s.geom) as strip_m,
        greatest(g.from_m::float, 0) as from_m,
        least(g.to_m::float, st_length(s.geom)) as to_m
    from gap as g
    inner join strip as s on g.strip_id = s.id
    cross join param as p
    where g.to_m - g.from_m between p.area_gap_min_m and p.area_gap_max_m
),

-- Ein Platz für ein Fahrzeug bleibt immer, sonst gilt der Umriss als zu ungenau.
kept as (
    select
        s.id as strip_id,
        max(upper(r.place) - lower(r.place)) as longest_m
    from strip as s
    inner join (
        select
            strip_id,
            strip_m,
            range_agg(numrange(from_m::numeric, to_m::numeric)) as places
        from cut
        where from_m < to_m
        group by strip_id, strip_m
    ) as c on s.id = c.strip_id
    cross join
        lateral unnest(
            nummultirange(numrange(0, c.strip_m::numeric)) - c.places
        ) as r (place)
    group by s.id
)

select
    c.strip_id,
    c.kind,
    st_buffer(
        st_linesubstring(c.geom, c.from_m / c.strip_m, c.to_m / c.strip_m), 0.5, 'endcap=flat'
    ) as geom
from cut as c
inner join strip as s on c.strip_id = s.id
inner join param_vehicle as v on s.orientation = v.orientation
inner join kept as k on c.strip_id = k.strip_id and v.footprint_m <= k.longest_m
where c.from_m < c.to_m;

-- Parkflächen, die für die angegebene Ausrichtung sehr schmal sind, zum Melden. Motorräder brauchen
-- weniger Platz.
create table shallow_area as
select
    s.area_key,
    'quer zur Straße nur ' || replace(round(m.depth_m::numeric, 1)::text, '.', ',') || ' m tief, '
    || case s.orientation
        when 'parallel' then 'ein längs geparktes Auto braucht dort '
        when 'diagonal' then 'ein schräg geparktes Auto braucht dort mindestens '
        else 'ein quer geparktes Auto braucht dort mindestens '
    end || replace(round(v.depth_m::numeric, 1)::text, '.', ',') || ' m' as detail
from area_shape as m
inner join strip as s on m.strip_id = s.id and s.row_no = 1
inner join param_vehicle as v on s.orientation = v.orientation
cross join param as p
where
    m.depth_m < p.area_shallow_share * v.depth_m
    and not 'vehicle_restriction' = any(s.restrictions || s.restrictions_temporary);
