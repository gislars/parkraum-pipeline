-- Teilt sich eine Straße in zwei Richtungsfahrbahnen, knickt die OSM-Linie zur Seite, der
-- Bordstein aber nicht. Außen läuft er deshalb gerade weiter, bis die Fahrbahn wieder in
-- Richtung der Straße führt (ADR 0032).
create table street_end as
select
    r.way_id,
    r.name,
    r.oneway in ('yes', '-1') as is_carriageway,
    -- Führt der Verkehr von diesem Ende aus in den Way hinein?
    e.is_start = (r.oneway = 'yes') as is_leaving,
    e.is_start,
    e.geom,
    e.inward
from road as r
cross join
    lateral (
        values
            (true, st_startpoint(r.geom), st_azimuth(st_pointn(r.geom, 1), st_pointn(r.geom, 2))),
            (false, st_endpoint(r.geom), st_azimuth(st_pointn(r.geom, -1), st_pointn(r.geom, -2)))
    ) as e (is_start, geom, inward)
where r.name is not null and not r.is_service and not st_isclosed(r.geom);

create index on street_end (geom);
analyze street_end (way_id, name, is_carriageway);

-- Äußere Fahrbahn je Seite, vom Knoten weg gesehen. `heading` ist die Richtung der Straße,
-- `kerb_m` der Abstand ihres Bordsteins auf dieser Seite.
create table split_side as
with branch as (
    select
        whole.way_id as whole_id,
        whole.is_start as whole_is_start,
        whole.geom,
        whole.name,
        whole.inward + pi() as heading,
        arm.way_id,
        arm.is_start,
        arm.turn,
        arm.turn < arm.other_turn as is_left
    from street_end as whole
    cross join param as p
    inner join street_end as leaving
        on
            whole.geom = leaving.geom
            and whole.name = leaving.name
            and leaving.is_carriageway
            and leaving.is_leaving
            and cos(whole.inward - leaving.inward) < -p.straight_min_cosine
    inner join street_end as entering
        on
            whole.geom = entering.geom
            and whole.name = entering.name
            and entering.is_carriageway
            and not entering.is_leaving
            and cos(whole.inward - entering.inward) < -p.straight_min_cosine
    cross join
        lateral (
            select
                -sin(leaving.inward - whole.inward) as leaving,
                -sin(entering.inward - whole.inward) as entering
        ) as turn
    cross join
        lateral (
            values
                (leaving.way_id, leaving.is_start, turn.leaving, turn.entering),
                (entering.way_id, entering.is_start, turn.entering, turn.leaving)
        ) as arm (way_id, is_start, turn, other_turn)
    where whole.is_carriageway is not true and turn.leaving != turn.entering
)

select distinct on (b.whole_id, b.whole_is_start, b.is_left)
    b.whole_id,
    b.whole_is_start,
    b.is_left,
    b.geom,
    b.name,
    b.heading,
    b.way_id,
    b.is_start,
    case when b.is_left = b.whole_is_start then r.kerb_right_m else r.kerb_left_m end as kerb_m
from branch as b
inner join road as r on b.whole_id = r.way_id
order by
    b.whole_id,
    b.whole_is_start,
    b.is_left,
    case when b.is_left then b.turn else -b.turn end,
    b.way_id;

-- Den Fahrbahnen folgen, bis ein Stück wieder in Richtung der Straße führt.
create table split_kerb as
with recursive walk as (
    select
        s.whole_id,
        s.whole_is_start,
        s.is_left,
        s.geom as split_geom,
        s.name,
        s.heading,
        s.kerb_m,
        s.way_id,
        s.is_start as enters_at_start,
        array[s.whole_id, s.way_id] as seen,
        0::double precision as before_m
    from split_side as s
    union all
    select
        w.whole_id,
        w.whole_is_start,
        w.is_left,
        w.split_geom,
        w.name,
        w.heading,
        w.kerb_m,
        following.way_id,
        following.is_start,
        w.seen || following.way_id,
        w.before_m + st_length(r.geom)
    from walk as w
    cross join param as p
    inner join road as r on w.way_id = r.way_id
    cross join
        lateral (
            select
                n.way_id,
                n.is_start
            from street_end as own
            inner join street_end as n on own.geom = n.geom and own.name = n.name
            where
                own.way_id = w.way_id
                and own.is_start != w.enters_at_start
                and n.way_id != all(w.seen)
                and cos(own.inward - n.inward) < -p.straight_min_cosine
            order by cos(own.inward - n.inward), n.way_id
            limit 1
        ) as following
    where
        w.before_m + st_length(r.geom) < p.split_reach_m
        and not exists (
            select 1 from st_dumpsegments(r.geom) as leg
            where
                abs(cos(st_azimuth(st_startpoint(leg.geom), st_endpoint(leg.geom)) - w.heading))
                >= p.split_min_cosine
        )
),

-- Erste Stelle in Richtung der Straße, als Anteil des Ways vom Knoten aus
traced as (
    select
        w.*,
        line.geom as line,
        aligned.share
    from walk as w
    cross join param as p
    inner join road as r on w.way_id = r.way_id
    cross join
        lateral (
            select case when w.enters_at_start then r.geom else st_reverse(r.geom) end as geom
        ) as line
    left join
        lateral (
            select leg.start_m / st_length(line.geom) as share
            from (
                select
                    d.path[1] as place,
                    st_azimuth(st_startpoint(d.geom), st_endpoint(d.geom)) as azimuth,
                    sum(st_length(d.geom)) over (order by d.path) - st_length(d.geom) as start_m
                from st_dumpsegments(line.geom) as d
            ) as leg
            where
                cos(leg.azimuth - w.heading) >= p.split_min_cosine
                and w.before_m + leg.start_m <= p.split_reach_m
            order by leg.place
            limit 1
        ) as aligned
        on true
),

-- Liegt die Fahrbahn dort schon neben der bisherigen, weitet sich die Straße wirklich.
straight as (
    select
        t.whole_id,
        t.whole_is_start,
        t.is_left
    from traced as t
    cross join lateral st_lineinterpolatepoint(t.line, t.share) as target (geom)
    where
        t.share is not null
        and st_distance(t.split_geom, target.geom)
        * abs(sin(st_azimuth(t.split_geom, target.geom) - t.heading)) < t.kerb_m
),

piece as (
    select
        t.way_id,
        case when t.is_left = t.enters_at_start then 'left' else 'right' end as side,
        t.enters_at_start,
        coalesce(t.share, 1) as share,
        t.heading,
        t.split_geom,
        -- Bordstein der Straße am Knoten
        t.heading + case when t.is_left then -pi() / 2 else pi() / 2 end as outward,
        t.kerb_m,
        t.line,
        t.whole_id
    from traced as t
    inner join straight as s
        on
            t.whole_id = s.whole_id
            and t.whole_is_start = s.whole_is_start
            and t.is_left = s.is_left
    where t.share is null or t.share > 0
)

-- Ein kurzes Stück zwischen zwei Teilungen gehört zur Straße mit der kleineren Nummer.
select distinct on (p.way_id, p.side, p.enters_at_start)
    p.way_id,
    p.side,
    p.enters_at_start,
    p.share,
    p.whole_id,
    case
        when p.enters_at_start then st_makeline(kerb.from_geom, kerb.to_geom)
        else st_makeline(kerb.to_geom, kerb.from_geom)
    end as geom
from piece as p
cross join
    lateral (
        select
            st_startpoint(p.line) as from_geom,
            st_lineinterpolatepoint(p.line, p.share) as to_geom
    ) as own
cross join
    lateral (
        select
            st_distance(p.split_geom, own.from_geom)
            * coalesce(cos(st_azimuth(p.split_geom, own.from_geom) - p.heading), 0) as from_m,
            st_distance(p.split_geom, own.to_geom)
            * coalesce(cos(st_azimuth(p.split_geom, own.to_geom) - p.heading), 0) as to_m
    ) as ahead
cross join
    lateral (
        select
            st_translate(
                p.split_geom,
                sin(p.outward) * p.kerb_m + sin(p.heading) * ahead.from_m,
                cos(p.outward) * p.kerb_m + cos(p.heading) * ahead.from_m
            ) as from_geom,
            st_translate(
                p.split_geom,
                sin(p.outward) * p.kerb_m + sin(p.heading) * ahead.to_m,
                cos(p.outward) * p.kerb_m + cos(p.heading) * ahead.to_m
            ) as to_geom
    ) as kerb
where ahead.to_m > ahead.from_m
order by p.way_id, p.side, p.enters_at_start, p.whole_id;

-- Reichen die geraden Stücke beider Enden zusammen über den ganzen Way, genügt eines.
delete from split_kerb as sk
using split_kerb as other
where
    sk.way_id = other.way_id
    and sk.side = other.side
    and sk.enters_at_start != other.enters_at_start
    and sk.share + other.share > 0.999
    and (sk.share, sk.enters_at_start) < (other.share, other.enters_at_start);

update kerb_line as k
set geom = changed.geom
from (
    select
        s.way_id,
        s.side,
        st_collect(part.geom order by part.place) as geom
    from (
        select
            way_id,
            side,
            coalesce(max(share) filter (where enters_at_start), 0) as from_share,
            1 - coalesce(max(share) filter (where not enters_at_start), 0) as to_share
        from split_kerb
        group by way_id, side
    ) as s
    inner join road as r on s.way_id = r.way_id
    inner join kerb_line as own on s.way_id = own.way_id and s.side = own.side
    cross join
        lateral (
            select
                case when sk.enters_at_start then 1 else 3 end as place,
                sk.geom
            from split_kerb as sk
            where sk.way_id = s.way_id and sk.side = s.side
            union all
            select
                2,
                d.geom
            from
                st_dump(
                    st_linemerge(
                        st_offsetcurve(
                            st_linesubstring(r.geom, s.from_share, s.to_share), own.offset_m
                        )
                    )
                ) as d
            where s.to_share - s.from_share > 0.001
        ) as part
    group by s.way_id, s.side
) as changed
where k.way_id = changed.way_id and k.side = changed.side;

-- Eine einzelne Linie bleibt eine einfache Linie.
update kerb_line as k
set geom = st_geometryn(k.geom, 1)
from split_kerb as sk
where k.way_id = sk.way_id and k.side = sk.side and st_numgeometries(k.geom) = 1;

analyze kerb_line;
