-- Ordnet Parkstreifen und Stellplätze den Teilstücken zu. Gegenüber einer Einmündung laufen
-- Streifen durch und gehören dann zu zwei Abschnitten, deshalb zählen die Plätze einzeln.

-- Seite in Richtung der Kante, nicht des Ways
create function pg_temp.edge_side(side text, dir integer) returns text
language sql immutable
return case when dir = 1 then side when side = 'left' then 'right' else 'left' end;

create table strip_way as
select
    s.id,
    s.way_id,
    s.side,
    s.capacity,
    s.length_m,
    s.lane_width_m,
    w.geom as way_geom,
    t.geom,
    st_length(w.geom) as way_m,
    st_linelocatepoint(w.geom, st_startpoint(t.geom)) * st_length(w.geom) as start_m,
    st_linelocatepoint(w.geom, st_endpoint(t.geom)) * st_length(w.geom) as end_m
from core.segment as s
cross join param as p
inner join network_way as w on s.way_id = w.way_id
cross join lateral st_transform(s.geom, p.srid::integer) as t (geom);
create unique index on strip_way (id);
analyze strip_way;

create table strip_piece as
select
    s.id,
    p.piece_id,
    s.length_m * case
        when s.m_to - s.m_from < 0.01 then 1
        else (least(p.m_to, s.m_to) - greatest(p.m_from, s.m_from)) / (s.m_to - s.m_from)
    end as length_m
from (
    select
        *,
        least(start_m, end_m) as m_from,
        greatest(start_m, end_m) as m_to
    from strip_way
) as s
inner join piece as p
    on
        s.way_id = p.way_id
        and case
            when s.m_to - s.m_from < 0.01
                then
                    s.m_from >= p.m_from - 0.001
                    and (s.m_from < p.m_to - 0.001 or p.m_to >= s.way_m - 0.001)
            -- Rundung an der Kreuzung ergibt sonst einen Streifen ohne Länge.
            else least(p.m_to, s.m_to) - greatest(p.m_from, s.m_from) >= 0.01
        end;
create index on strip_piece (id);
analyze strip_piece;

create table space_piece as
select
    s.id,
    s.segment_id,
    n.piece_id,
    s.side
from (
    select
        o.id,
        o.segment_id,
        w.side,
        st_linelocatepoint(w.way_geom, st_transform(o.geom, r.srid::integer)) * w.way_m as m
    from core.space as o
    cross join param as r
    inner join strip_way as w on o.segment_id = w.id
) as s
-- Nur Teilstücke mit seinem Parkstreifen. In Kurven ragt ein Platz sonst darüber hinaus.
cross join lateral (
    select p.piece_id
    from strip_piece as g
    inner join piece as p on g.piece_id = p.piece_id
    where g.id = s.segment_id
    order by greatest(p.m_from - s.m, s.m - p.m_to, 0) asc, p.m_from desc
    limit 1
) as n;
create index on space_piece (piece_id);
analyze space_piece;
