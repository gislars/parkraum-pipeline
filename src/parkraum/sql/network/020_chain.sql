-- Teilt die Ways an Kreuzungen und verbindet, was OSM mitten im Block teilt.
create table vertex as
select
    v.way_id,
    v.ord,
    v.node_id,
    v.geom,
    v.is_end,
    sum(v.step_m) over (partition by v.way_id order by v.ord) as m
from (
    select
        w.way_id,
        d.path[1] as ord,
        w.nodes[d.path[1]] as node_id,
        d.geom,
        d.path[1] in (1, cardinality(w.nodes)) as is_end,
        coalesce(
            st_distance(d.geom, lag(d.geom) over (partition by w.way_id order by d.path[1])), 0
        ) as step_m
    from network_way as w
    cross join lateral st_dumppoints(w.geom) as d
) as v;
create index on vertex (way_id, ord);
create index on vertex (node_id);
analyze vertex;

-- Hier endet eine Kante: Kreuzung, Straßenende oder Wechsel von Name, Straßentyp, Fahrtrichtung.
create table break_node as
with way_end as (
    select
        v.node_id,
        w.name,
        w.highway,
        -- 1: Verkehr führt vom Knoten weg, -1: zum Knoten hin, 0: beides
        case when v.ord = 1 then w.flow else -w.flow end as flow
    from vertex as v
    inner join network_way as w on v.way_id = w.way_id
    where v.is_end
),

changed as (
    select node_id
    from way_end
    group by node_id
    having
        count(distinct coalesce(name, '')) > 1
        or count(distinct highway) > 1
        or sum(flow) != 0
        or min(abs(flow)) != max(abs(flow))
),

degree as (
    select
        node_id,
        sum(case when is_end then 1 else 2 end)::integer as arms,
        (array_agg(geom))[1] as geom
    from vertex
    group by node_id
)

select
    d.node_id,
    d.arms,
    d.geom,
    case when d.arms >= 3 then 'junction' when d.arms = 1 then 'end' else 'change' end as kind
from degree as d
where d.arms != 2 or d.node_id in (select c.node_id from changed as c);
create unique index on break_node (node_id);
analyze break_node;

-- Teilstücke der Ways zwischen zwei Trennstellen
create table piece as
with cut as (
    select
        v.way_id,
        v.ord,
        v.node_id,
        v.m
    from vertex as v
    where v.is_end or v.node_id in (select b.node_id from break_node as b)
),

part as (
    select
        way_id,
        ord as ord_from,
        node_id as node_from,
        m as m_from,
        row_number() over (partition by way_id order by ord) as number,
        lead(ord) over (partition by way_id order by ord) as ord_to,
        lead(node_id) over (partition by way_id order by ord) as node_to,
        lead(m) over (partition by way_id order by ord) as m_to
    from cut
)

select
    -- Ein Way hat in OSM höchstens 2.000 Knoten.
    p.way_id * 2000 + p.number as piece_id,
    p.way_id,
    p.node_from,
    p.node_to,
    p.m_from,
    p.m_to,
    p.m_to - p.m_from as length_m,
    g.geom
from part as p
cross join
    lateral (
        select st_makeline(v.geom order by v.ord) as geom
        from vertex as v
        where v.way_id = p.way_id and v.ord between p.ord_from and p.ord_to
    ) as g
where p.ord_to is not null;
create unique index on piece (piece_id);
create index on piece (way_id);
analyze piece;

create table directed as
select
    piece_id,
    1 as dir,
    node_from as a,
    node_to as b
from piece
union all
select
    piece_id,
    -1 as dir,
    node_to as a,
    node_from as b
from piece;
create index on directed (a);
analyze directed;

-- Jede Kette entsteht aus beiden Richtungen, behalten wird die Fahrtrichtung oder sonst die des
-- kleinsten Teilstücks.
create table chain as
with recursive walk as (
    select
        d.piece_id * d.dir as chain_id,
        1 as pos,
        d.piece_id,
        d.dir,
        d.a,
        d.b,
        array[d.piece_id] as seen
    from directed as d
    inner join break_node as n on d.a = n.node_id
    union all
    select
        w.chain_id,
        w.pos + 1,
        d.piece_id,
        d.dir,
        d.a,
        d.b,
        w.seen || d.piece_id
    from walk as w
    inner join directed as d on w.b = d.a and d.piece_id != all(w.seen)
    where not exists (
        select 1 from break_node as n
        where n.node_id = w.b
    )
),

rated as (
    select
        w.*,
        min(w.piece_id) over (partition by w.chain_id) as edge_id,
        w.dir = case when r.flow = -1 then -1 else 1 end as is_wanted
    from walk as w
    inner join piece as p on w.piece_id = p.piece_id
    inner join network_way as r on p.way_id = r.way_id
),

chosen as (
    select distinct on (edge_id)
        edge_id,
        chain_id
    from rated
    where piece_id = edge_id
    order by edge_id asc, is_wanted desc, chain_id asc
)

select
    r.edge_id,
    r.pos,
    r.piece_id,
    r.dir,
    r.a,
    r.b
from rated as r
inner join chosen as c on r.edge_id = c.edge_id and r.chain_id = c.chain_id;

-- Ringe ohne jede Kreuzung: Jeder Way bleibt für sich, seine Enden werden zu Trennstellen.
create table ring as
select
    p.piece_id,
    p.way_id,
    p.node_from,
    p.node_to
from piece as p
where
    not exists (
        select 1 from chain as c
        where c.piece_id = p.piece_id
    );

insert into break_node (node_id, arms, geom, kind)
select distinct on (v.node_id)
    v.node_id,
    2 as arms,
    v.geom,
    'change' as kind
from ring as r
inner join vertex as v on r.way_id = v.way_id and v.node_id in (r.node_from, r.node_to)
order by v.node_id;

insert into chain (edge_id, pos, piece_id, dir, a, b)
select
    r.piece_id as edge_id,
    1 as pos,
    r.piece_id,
    1 as dir,
    r.node_from,
    r.node_to
from ring as r;
create unique index on chain (piece_id);
create index on chain (edge_id);
analyze chain;
