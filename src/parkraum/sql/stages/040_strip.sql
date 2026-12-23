-- Alle Parkstreifen vor dem Ausstanzen: entlang der Straßenlinie oder aus einer
-- separat erfassten Parkfläche. Ab hier werden beide gleich behandelt (ADR 0009).
create table parking_area as
select
    a.area_id,
    i.cell_x,
    i.cell_y,
    i.is_output,
    a.position,
    a.location,
    a.orientation,
    a.capacity,
    a.disabled,
    a.fee,
    a.fee_conditional,
    a.access,
    a.zone,
    a.maxstay,
    a.restriction,
    a.restriction_conditional,
    -- Private Flächen und Taxistände belegen Platz, zählen aber nicht als Parkraum.
    a.access is distinct from 'private' and not a.is_taxi_rank as is_counted,
    st_transform(a.geom, p.srid) as geom_local
from input_area as i
inner join osm.parking_area as a on i.area_id = a.area_id
cross join param as p;

alter table parking_area add primary key (area_id);
create index on parking_area using gist (geom_local);
analyze parking_area;

-- An welchem Bordstein es hinter dem Ende eines Ways geradeaus weitergeht.
create table kerb_link as
with way_end as (
    select
        r.way_id,
        e.is_start,
        e.geom,
        e.inward
    from road as r
    cross join lateral (
        values
            (true, st_startpoint(r.geom), st_azimuth(st_pointn(r.geom, 1), st_pointn(r.geom, 2))),
            (false, st_endpoint(r.geom), st_azimuth(st_pointn(r.geom, -1), st_pointn(r.geom, -2)))
    ) as e (is_start, geom, inward)
)

select distinct on (own.id, o.is_start)
    own.id as kerb_line_id,
    o.is_start as leaves_at_start,
    following.id as next_id,
    f.is_start as enters_at_start
from way_end as o
inner join way_end as f on o.geom = f.geom and o.way_id != f.way_id
inner join kerb_line as own on o.way_id = own.way_id
inner join kerb_line as following
    on
        f.way_id = following.way_id
        -- Treffen zwei Anfänge oder zwei Enden zusammen, tauschen links und rechts.
        and (own.side = following.side) = (o.is_start != f.is_start)
where cos(o.inward - f.inward) < -0.7
order by own.id, o.is_start, cos(o.inward - f.inward), following.id;

create index on kerb_link (kerb_line_id);
analyze kerb_link;

-- Nächster Bordstein je Fläche. Auf dem Mittelstreifen zusätzlich der gegenüber,
-- falls dort zwei Reihen liegen.
create table area_anchor as
select
    a.area_id,
    1 as row_no,
    near.id as kerb_line_id
from parking_area as a
cross join param as p
cross join lateral (
    select k.id
    from kerb_line as k
    where st_dwithin(k.geom, a.geom_local, p.area_reach_m)
    order by st_distance(k.geom, st_centroid(a.geom_local)), k.id
    limit 1
) as near;

insert into area_anchor (area_id, row_no, kerb_line_id)
select
    a.area_id,
    2,
    opposite.id
from area_anchor as n
inner join parking_area as a on n.area_id = a.area_id
inner join kerb_line as own on n.kerb_line_id = own.id
cross join param as p
cross join lateral st_centroid(a.geom_local) as center (geom)
cross join
    lateral (
        select k.id
        from kerb_line as k
        where
            st_dwithin(k.geom, a.geom_local, p.area_reach_m)
            and cos(
                st_azimuth(center.geom, st_closestpoint(k.geom, center.geom))
                - st_azimuth(center.geom, st_closestpoint(own.geom, center.geom))
            ) < -0.7
        order by st_distance(k.geom, center.geom), k.id
        limit 1
    ) as opposite
where a.location = 'median';

-- Abschnitt des Bordsteins neben jeder Fläche. Reicht sie über das Ende eines Ways
-- hinaus, geht es am anschließenden Way weiter.
create table area_kerb as
with recursive chain as (
    select
        area_id,
        row_no,
        kerb_line_id,
        0 as place,
        d.step,
        d.step = -1 as leaves_at_start,
        0::double precision as gap
    from area_anchor
    cross join (values (1), (-1)) as d (step)
    union all
    select
        c.area_id,
        c.row_no,
        l.next_id,
        c.place + c.step,
        c.step,
        not l.enters_at_start,
        -- So weit liegt die Fläche vom entferntesten Übergang auf dem Weg weg.
        greatest(
            c.gap,
            st_distance(
                a.geom_local,
                case when c.leaves_at_start then st_startpoint(r.geom) else st_endpoint(r.geom) end
            )
        )
    from chain as c
    inner join kerb_link as l
        on c.kerb_line_id = l.kerb_line_id and c.leaves_at_start = l.leaves_at_start
    inner join kerb_line as k on l.next_id = k.id
    inner join kerb_line as own on c.kerb_line_id = own.id
    inner join road as r on own.way_id = r.way_id
    inner join parking_area as a on c.area_id = a.area_id
    cross join param as p
    where st_dwithin(k.geom, a.geom_local, p.area_reach_m) and abs(c.place) < 10
),

-- An einem Ring führen beide Richtungen zum selben Bordstein. Es zählt die, deren
-- Übergang näher an der Fläche liegt.
member as (
    select distinct on (c.area_id, c.row_no, c.kerb_line_id)
        c.area_id,
        c.row_no,
        c.kerb_line_id,
        c.place,
        c.leaves_at_start = (c.step = 1) as is_reversed,
        r.geom as road_geom,
        longest.geom
    from chain as c
    inner join kerb_line as k on c.kerb_line_id = k.id
    inner join road as r on k.way_id = r.way_id
    cross join
        lateral (
            select d.geom
            from st_dump(k.geom) as d
            order by st_length(d.geom) desc, d.path
            limit 1
        ) as longest
    where c.place != 0 or c.step = 1
    order by c.area_id, c.row_no, c.kerb_line_id, c.gap, abs(c.place), c.place
),

-- Jeder Punkt der Fläche zählt nur für den nächsten Way. Sonst lägen an Knicken
-- Abschnitte doppelt.
located as (
    select distinct on (m.area_id, m.row_no, v.path)
        m.*,
        st_linelocatepoint(m.geom, v.geom) as fraction
    from member as m
    inner join parking_area as a on m.area_id = a.area_id
    cross join lateral st_dumppoints(st_segmentize(a.geom_local, 0.5)) as v
    order by m.area_id, m.row_no, v.path, st_distance(m.road_geom, v.geom), abs(m.place), m.place
)

select
    area_id,
    row_no,
    kerb_line_id,
    place,
    case
        when is_reversed then st_reverse(st_linesubstring(geom, min(fraction), max(fraction)))
        else st_linesubstring(geom, min(fraction), max(fraction))
    end as geom
from located
group by area_id, row_no, kerb_line_id, place, is_reversed, geom
having (max(fraction) - min(fraction)) * st_length(geom) > 0.05;

-- Eine zweite Reihe gibt es nur, wenn der Mittelstreifen tief genug dafür ist.
delete from area_kerb as ak
using parking_area as a, param as p, param_strip_width as w
where
    ak.row_no = 2
    and ak.area_id = a.area_id
    and w.orientation = coalesce(a.orientation, 'parallel')
    and st_area(a.geom_local) < p.double_row_depth * w.width_m * (
        select sum(st_length(first_row.geom))
        from area_kerb as first_row
        where first_row.area_id = ak.area_id and first_row.row_no = 1
    );

create index on area_kerb (area_id);
analyze area_kerb;

create table strip as
with line as (
    select
        area_id,
        row_no,
        st_makeline(geom order by place) as geom
    from area_kerb
    group by area_id, row_no
),

source as (
    select
        -- Dauerhaft gleiche Nummern: Way links 0, rechts 1, Fläche 2 und 3 je Reihe,
        -- Relation 4 und 5.
        r.way_id * 8 + (k.side = 'right')::integer as id,
        r.way_id * 8 + (k.side = 'right')::integer as capacity_group,
        r.cell_x,
        r.cell_y,
        k.id as kerb_line_id,
        null::bigint as area_id,
        1 as row_no,
        k.position,
        k.orientation,
        k.capacity_tagged,
        k.fee,
        k.fee_conditional,
        k.access,
        k.zone,
        k.maxstay,
        k.restriction,
        k.restriction_conditional,
        null::text as disabled,
        k.geom
    from kerb_line as k
    inner join road as r on k.way_id = r.way_id
    where k.status = 'parking' and r.is_output
    union all
    select
        code.base + n.row_no - 1,
        -- Eine erfasste Kapazität gilt für beide Reihen einer Fläche zusammen.
        code.base,
        a.cell_x,
        a.cell_y,
        n.kerb_line_id,
        a.area_id,
        n.row_no,
        a.position,
        a.orientation,
        a.capacity,
        a.fee,
        a.fee_conditional,
        a.access,
        a.zone,
        a.maxstay,
        a.restriction,
        a.restriction_conditional,
        a.disabled,
        l.geom
    from line as l
    inner join area_anchor as n on l.area_id = n.area_id and l.row_no = n.row_no
    inner join parking_area as a on l.area_id = a.area_id
    cross join
        lateral (
            select abs(a.area_id) * 8 + case when a.area_id < 0 then 4 else 2 end as base
        ) as code
    where a.is_counted and a.is_output
)

select * from source;

alter table strip add primary key (id);
analyze strip;

-- Bordsteine, an denen ein Streifen liegt.
create table strip_kerb as
select
    s.id as strip_id,
    s.kerb_line_id
from strip as s
where s.area_id is null
union
select
    s.id,
    ak.kerb_line_id
from strip as s
inner join area_kerb as ak on s.area_id = ak.area_id and s.row_no = ak.row_no;

create index on strip_kerb (kerb_line_id);
analyze strip_kerb;
