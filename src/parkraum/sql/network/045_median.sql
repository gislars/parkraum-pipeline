-- Beide Richtungsfahrbahnen einer Straße und die Stücke, die ihren Mittelstreifen queren
create table carriageway as
select
    edge_id,
    name,
    length_m,
    geom,
    st_azimuth(st_startpoint(geom), st_endpoint(geom)) as azimuth
from edge_line
where is_oneway and name is not null and not is_connector;
create index on carriageway using gist (geom);
analyze carriageway;

-- Gleicher Name, Gegenrichtung, die andere liegt links (Rechtsverkehr), und ein ausreichender Teil
-- der kürzeren verläuft neben der längeren.
create table carriageway_pair as
with beside as (
    select
        a.edge_id as longer,
        b.edge_id as shorter,
        a.geom,
        -- Mitte der kürzeren und die Stelle der längeren daneben
        m.geom as middle,
        st_linelocatepoint(a.geom, m.geom) as share
    from carriageway as a
    cross join param as p
    inner join carriageway as b
        on
            a.name = b.name
            and (a.length_m, a.edge_id) > (b.length_m, b.edge_id)
            and st_dwithin(a.geom, b.geom, p.carriageway_gap_m)
    cross join lateral st_lineinterpolatepoint(b.geom, 0.5) as m (geom)
    where
        -cos(a.azimuth - b.azimuth) > p.straight_min_cosine
        and st_length(
            st_intersection(b.geom, st_buffer(a.geom, p.carriageway_gap_m, 'endcap=flat'))
        ) >= p.carriageway_beside_share * b.length_m
),

pair as (
    select
        longer,
        shorter
    from beside
    where
        -- Die Richtung gilt an dieser Stelle. Vom Anfang zum Ende gemessen läge im Bogen die
        -- falsche Seite links.
        sin(
            st_azimuth(st_lineinterpolatepoint(geom, share), middle)
            - st_azimuth(
                st_lineinterpolatepoint(geom, greatest(share - 0.01, 0)),
                st_lineinterpolatepoint(geom, least(share + 0.01, 1))
            )
        ) < 0
)

select
    longer as a,
    shorter as b
from pair
union all
select
    shorter as a,
    longer as b
from pair;
create index on carriageway_pair (a, b);
analyze carriageway_pair;

-- Queren diese Stücke einen breiten Mittelstreifen, gehören sie wie an einem schmalen zur Kreuzung.
-- Längs laufende Fahrbahnen dazwischen und Querstraßen mit zwei Fahrbahnen bleiben Abschnitte.
update edge_line as e
set is_connector = true
from param as p
where
    not e.is_connector
    and e.capacity = 0
    and e.length_m < p.network_median_m
    and not exists (
        select 1 from carriageway_pair as o
        where o.a = e.edge_id
    )
    -- Der Ring um einen Platz quert keinen Mittelstreifen und fiele sonst nur zum Teil weg.
    and not exists (
        select 1 from network_way as r
        where r.way_id = any(e.way_ids) and r.is_circular
    )
    -- Das Ende einer Straße, deren Fahrbahn hier nur ihre Art wechselt
    and not exists (
        select 1 from joint as j
        where e.edge_id in (j.a, j.b)
    )
    and exists (
        select 1
        from crossing as f
        inner join crossing as fn on f.junction_id = fn.junction_id
        inner join edge_line as x on fn.node_id in (x.from_node, x.to_node)
        inner join carriageway_pair as c on x.edge_id = c.a
        inner join edge_line as y on c.b = y.edge_id
        inner join crossing as yn on yn.node_id in (y.from_node, y.to_node)
        inner join crossing as t on yn.junction_id = t.junction_id
        cross join param as q
        cross join
            lateral (values (x.geom), (y.geom)) as w (geom)
        where
            f.node_id = e.from_node
            and t.node_id = e.to_node
            and f.junction_id != t.junction_id
            and abs(
                cos(
                    st_azimuth(st_startpoint(e.geom), st_endpoint(e.geom))
                    - st_azimuth(st_startpoint(w.geom), st_endpoint(w.geom))
                )
            ) < q.straight_min_cosine
    );

-- Ihre beiden Enden sind jetzt eine Kreuzung.
truncate crossing;
insert into crossing (node_id, junction_id)
select
    node_id,
    junction_id
from connected_node;
analyze crossing;

create table junction as
select
    c.junction_id,
    st_centroid(st_collect(b.geom)) as geom
from crossing as c
inner join break_node as b on c.node_id = b.node_id
group by c.junction_id;
create unique index on junction (junction_id);
analyze junction;
