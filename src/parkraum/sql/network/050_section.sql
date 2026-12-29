-- Straßenabschnitte: Beide Richtungsfahrbahnen einer Straße gehören zusammen, ebenso Stücke,
-- zwischen denen nur Straßentyp oder Fahrtrichtung wechselt.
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
select
    a.edge_id as a,
    b.edge_id as b
from carriageway as a
cross join param as p
inner join carriageway as b
    on
        a.edge_id != b.edge_id
        and a.name = b.name
        and st_dwithin(a.geom, b.geom, p.carriageway_gap_m)
where
    -cos(a.azimuth - b.azimuth) > p.straight_min_cosine
    -- Mitte der kürzeren links der längeren
    and case
        when a.length_m >= b.length_m
            then
                sin(
                    st_azimuth(st_startpoint(a.geom), st_lineinterpolatepoint(b.geom, 0.5))
                    - a.azimuth
                ) < 0
        else
            sin(
                st_azimuth(st_startpoint(b.geom), st_lineinterpolatepoint(a.geom, 0.5))
                - b.azimuth
            ) < 0
    end
    and case
        when a.length_m >= b.length_m
            then
                st_length(
                    st_intersection(
                        b.geom, st_buffer(a.geom, p.carriageway_gap_m, 'endcap=flat')
                    )
                )
        else
            st_length(
                st_intersection(a.geom, st_buffer(b.geom, p.carriageway_gap_m, 'endcap=flat'))
            )
    end >= p.carriageway_beside_share * least(a.length_m, b.length_m);

create table section_edge as
with recursive link as (
    select
        a,
        b
    from carriageway_pair
    union
    select
        a,
        b
    from joint
    union
    select
        b,
        a
    from joint
),

reach as (
    select
        edge_id as start_id,
        edge_id
    from edge_line
    where not is_connector
    union
    select
        r.start_id,
        l.b
    from reach as r
    inner join link as l on r.edge_id = l.a
)

select
    start_id as edge_id,
    min(edge_id) as section_id,
    start_id in (select p.a from carriageway_pair as p) as is_dual_carriageway
from reach
group by start_id;
create unique index on section_edge (edge_id);
create index on section_edge (section_id);
analyze section_edge;

-- Nach der längsten Kante richten sich Name, Richtung und Region des ganzen Abschnitts.
create table section_main as
select distinct on (s.section_id)
    s.section_id,
    s.edge_id,
    e.is_output
from section_edge as s
inner join edge_line as e on s.edge_id = e.edge_id
order by s.section_id asc, e.length_m desc, s.edge_id asc;
create unique index on section_main (section_id);
analyze section_main;

-- Dauerhafte Kennungen aus OSM-Knoten und Straßenname, unabhängig von der Teilung der Ways und
-- ihrer Richtung. Verbinden mehrere Stücke dieselben Knoten, unterscheidet sie ihre Lage
-- zueinander: N, E, S oder W. Reicht das nicht, etwa bei doppelt erfassten Ways, zählt eine
-- Nummer weiter.
create function pg_temp.position_suffix(point geometry, others geometry) returns text
language sql immutable
return coalesce(
    '-' || (array['N', 'E', 'S', 'W'])[
        round(degrees(st_azimuth(st_centroid(others), point)) / 90)::integer % 4 + 1
    ],
    ''
);

create function pg_temp.numbered(key text, number bigint) returns text
language sql immutable
return key || case when number > 1 then '-' || number else '' end;

create table edge_key as
with labelled as (
    select
        edge_id,
        from_node <= to_node as is_ascending,
        concat_ws(
            '-', least(from_node, to_node), greatest(from_node, to_node), coalesce(name, highway)
        ) as key,
        st_lineinterpolatepoint(geom, 0.5) as middle
    from edge_line
),

placed as (
    select
        edge_id,
        is_ascending,
        key || case
            when count(*) over (partition by key) > 1
                then pg_temp.position_suffix(middle, st_collect(middle) over (partition by key))
            else ''
        end as key
    from labelled
)

select
    edge_id,
    is_ascending,
    pg_temp.numbered(key, row_number() over (partition by key order by edge_id)) as key
from placed;
create unique index on edge_key (edge_id);
analyze edge_key;

-- Enden eines Abschnitts: die beiden Kreuzungen, die am weitesten auseinander liegen. Bei
-- getrennten Fahrbahnen kann jede an anderen Querstraßen geteilt sein.
create table section_key as
with touched as (
    select
        s.section_id,
        c.junction_id,
        j.geom,
        -- keine Kreuzung, die Straße geht dort weiter
        bool_and(c.node_id in (select o.node_id from joint as o)) as is_inner
    from section_edge as s
    inner join edge_line as e on s.edge_id = e.edge_id
    inner join crossing as c on c.node_id in (e.from_node, e.to_node)
    inner join junction as j on c.junction_id = j.junction_id
    group by s.section_id, c.junction_id, j.geom
),

ends as (
    select distinct on (f.section_id)
        f.section_id,
        f.junction_id as a,
        t.junction_id as b,
        f.geom as a_geom,
        t.geom as b_geom
    from touched as f
    inner join touched as t on f.section_id = t.section_id and f.junction_id <= t.junction_id
    order by
        f.section_id asc,
        f.is_inner or t.is_inner asc,
        st_distance(f.geom, t.geom) desc,
        f.junction_id asc,
        t.junction_id asc
),

labelled as (
    select
        n.*,
        concat_ws('-', n.a, n.b, coalesce(e.name, e.highway)) as key,
        st_lineinterpolatepoint(e.geom, 0.5) as middle,
        -- von und bis wie bei der längsten Kante
        st_distance(st_startpoint(e.geom), n.a_geom) + st_distance(st_endpoint(e.geom), n.b_geom)
        <= st_distance(st_startpoint(e.geom), n.b_geom)
        + st_distance(st_endpoint(e.geom), n.a_geom) as is_ascending
    from ends as n
    inner join section_main as m on n.section_id = m.section_id
    inner join edge_line as e on m.edge_id = e.edge_id
),

placed as (
    select
        section_id,
        key || case
            when count(*) over (partition by key) > 1
                then pg_temp.position_suffix(middle, st_collect(middle) over (partition by key))
            else ''
        end as key,
        case when is_ascending then a else b end as from_junction_id,
        case when is_ascending then b else a end as to_junction_id,
        case when is_ascending then a_geom else b_geom end as from_geom,
        case when is_ascending then b_geom else a_geom end as to_geom
    from labelled
)

select
    section_id,
    from_junction_id,
    to_junction_id,
    from_geom,
    to_geom,
    pg_temp.numbered(key, row_number() over (partition by key order by section_id)) as key
from placed;
create unique index on section_key (section_id);
analyze section_key;
