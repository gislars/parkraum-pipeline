-- Kanten von Trennstelle zu Trennstelle
create table edge_line as
with line as (
    select
        c.edge_id,
        (array_agg(c.a order by c.pos))[1] as from_node,
        (array_agg(c.b order by c.pos desc))[1] as to_node,
        array_agg(p.way_id order by c.pos) as way_ids,
        min(w.name) as name,
        min(w.highway) as highway,
        bool_or(w.flow != 0) as is_oneway,
        sum(p.length_m) as length_m,
        st_removerepeatedpoints(
            st_makeline(
                case when c.dir = 1 then p.geom else st_reverse(p.geom) end
                order by c.pos
            )
        ) as geom
    from chain as c
    inner join piece as p on c.piece_id = p.piece_id
    inner join network_way as w on p.way_id = w.way_id
    group by c.edge_id
),

space_sum as (
    select
        c.edge_id,
        count(*) as capacity,
        count(*) filter (where pg_temp.edge_side(s.side, c.dir) = 'left') as capacity_left
    from space_piece as s
    inner join chain as c on s.piece_id = c.piece_id
    group by c.edge_id
),

lane as (
    select
        c.edge_id,
        min(s.lane_width_m) as lane_width_min_m
    from strip_piece as g
    cross join param as p
    inner join strip_way as s on g.id = s.id
    inner join chain as c on g.piece_id = c.piece_id
    where g.length_m >= p.network_lane_min_m
    group by c.edge_id
)

select
    l.*,
    n.lane_width_min_m,
    coalesce(s.capacity, 0) as capacity,
    coalesce(s.capacity_left, 0) as capacity_left,
    false as is_connector,
    exists(
        select 1 from region_area as a
        where st_intersects(a.geom, st_transform(st_lineinterpolatepoint(l.geom, 0.5), 3857))
    ) as is_output
from line as l
left join space_sum as s on l.edge_id = s.edge_id
left join lane as n on l.edge_id = n.edge_id;
create unique index on edge_line (edge_id);
create index on edge_line (from_node);
create index on edge_line (to_node);
analyze edge_line;

-- Hier wechselt nur Straßentyp oder Fahrtrichtung: Das Netz trennt, die Straße geht weiter. Eine
-- Fußgängerzone bleibt für sich, ihre Länge ohne Stellplätze würde den Wert der Straße verfälschen.
create table joint as
select
    n.node_id,
    min(n.edge_id) as a,
    max(n.edge_id) as b
from (
    select
        from_node as node_id,
        edge_id,
        name,
        highway
    from edge_line
    union all
    select
        to_node as node_id,
        edge_id,
        name,
        highway
    from edge_line
) as n
inner join break_node as k on n.node_id = k.node_id
where k.kind = 'change'
group by n.node_id
having
    count(distinct n.edge_id) = 2
    and count(n.name) = 2
    and count(distinct n.name) = 1
    and count(distinct n.highway = 'pedestrian') = 1;
create unique index on joint (node_id);
create index on joint (a);
create index on joint (b);
analyze joint;

-- Kanten, die so zusammenhängen
create table edge_run as
with recursive link as (
    select
        a,
        b
    from joint
    union all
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
    union
    select
        r.start_id,
        l.b
    from reach as r
    inner join link as l on r.edge_id = l.a
)

select
    start_id as edge_id,
    min(edge_id) as run_id
from reach
group by start_id;
create unique index on edge_run (edge_id);
create index on edge_run (run_id);
analyze edge_run;

create table run_sum as
select
    r.run_id,
    sum(e.length_m) as length_m,
    sum(e.capacity) as capacity,
    bool_or('end' in (f.kind, t.kind)) as has_end
from edge_run as r
inner join edge_line as e on r.edge_id = e.edge_id
inner join break_node as f on e.from_node = f.node_id
inner join break_node as t on e.to_node = t.node_id
group by r.run_id;
create unique index on run_sum (run_id);
analyze run_sum;

-- Kurze Stücke ohne Parken zwischen zwei Knoten liegen meist im Inneren einer Kreuzung. Das Netz
-- braucht sie, die Straße nicht. Stummel am Straßenende gehören nicht dazu.
update edge_line as e
set is_connector = true
from edge_run as r, run_sum as s, param as p
where
    e.edge_id = r.edge_id
    and r.run_id = s.run_id
    and s.length_m < p.network_connector_m
    and s.capacity = 0
    and not s.has_end;

-- Knoten, die nur kurze Stücke trennen, sind zusammen eine Kreuzung.
create table crossing as
with recursive arm as (
    select
        from_node as a,
        to_node as b
    from edge_line
    where is_connector
    union
    select
        to_node,
        from_node
    from edge_line
    where is_connector
),

reach as (
    select
        node_id as start_id,
        node_id
    from break_node
    union
    select
        r.start_id,
        a.b
    from reach as r
    inner join arm as a on r.node_id = a.a
)

select
    start_id as node_id,
    min(node_id) as junction_id
from reach
group by start_id;
create unique index on crossing (node_id);
create index on crossing (junction_id);
analyze crossing;

-- Auch längere Stücke gehören zur Kreuzung, wenn beide Enden schon zu ihr gehören, zum Beispiel die
-- Fahrbahn gegenüber einer Einmündung an einer Mittelinsel. Wendeschleifen bleiben Abschnitte.
update edge_line as e
set is_connector = true
from edge_run as r, run_sum as s, (
    select n.run_id
    from edge_run as n
    inner join edge_line as l on n.edge_id = l.edge_id
    cross join lateral (values (l.from_node), (l.to_node)) as d (node_id)
    inner join crossing as c on d.node_id = c.node_id
    where
        not exists (
            select 1 from joint as j
            where j.node_id = c.node_id
        )
    group by n.run_id
    having count(distinct c.node_id) = 2 and count(distinct c.junction_id) = 1
) as o, param as p
where
    not e.is_connector
    and e.edge_id = r.edge_id
    and r.run_id = s.run_id
    and r.run_id = o.run_id
    and s.capacity = 0
    and s.length_m < p.network_junction_m;

create table junction as
select
    c.junction_id,
    st_centroid(st_collect(b.geom)) as geom
from crossing as c
inner join break_node as b on c.node_id = b.node_id
group by c.junction_id;
create unique index on junction (junction_id);
analyze junction;
