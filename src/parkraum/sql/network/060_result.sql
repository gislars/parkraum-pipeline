-- Kanten, Straßenseiten und Abschnitte dieser Region mit ihren Stellplätzen
create table junction_street as
select distinct
    c.junction_id,
    e.name
from edge_line as e
inner join crossing as c on c.node_id in (e.from_node, e.to_node)
where e.name is not null;
create index on junction_street (junction_id);
analyze junction_street;

create table edge as
select
    e.edge_id,
    s.section_id,
    e.name,
    e.highway,
    e.from_node,
    e.to_node,
    f.junction_id as from_junction_id,
    t.junction_id as to_junction_id,
    x.names as from_street,
    y.names as to_street,
    e.is_oneway,
    e.is_connector,
    e.length_m,
    e.capacity,
    e.capacity_left,
    e.lane_width_min_m,
    e.way_ids,
    e.geom,
    coalesce(s.is_dual_carriageway, false) as is_dual_carriageway
from edge_line as e
inner join crossing as f on e.from_node = f.node_id
inner join crossing as t on e.to_node = t.node_id
left join section_edge as s on e.edge_id = s.edge_id
left join section_main as m on s.section_id = m.section_id
cross join
    lateral (
        select string_agg(j.name, ' / ' order by j.name) as names
        from junction_street as j
        where j.junction_id = f.junction_id and j.name is distinct from e.name
    ) as x
cross join
    lateral (
        select string_agg(j.name, ' / ' order by j.name) as names
        from junction_street as j
        where j.junction_id = t.junction_id and j.name is distinct from e.name
    ) as y
-- Ein Abschnitt gehört als Ganzes zur Region, sonst fehlte an der Grenze eine Fahrbahn.
where coalesce(m.is_output, e.is_output);
create unique index on edge (edge_id);
analyze edge;

-- Endet die Querstraße an der anderen Fahrbahn, fehlt ihr Name hier. Sie verläuft entgegengesetzt.
update edge
set
    from_street = coalesce(edge.from_street, o.from_street),
    to_street = coalesce(edge.to_street, o.to_street)
from (
    select
        e.edge_id,
        min(f.to_street) filter (
            where
            st_distance(st_endpoint(f.geom), st_startpoint(e.geom)) < r.carriageway_gap_m
        ) as from_street,
        min(f.from_street) filter (
            where
            st_distance(st_startpoint(f.geom), st_endpoint(e.geom)) < r.carriageway_gap_m
        ) as to_street
    from edge as e
    cross join param as r
    inner join carriageway_pair as p on e.edge_id = p.a
    inner join edge as f on p.b = f.edge_id
    group by e.edge_id
) as o
where edge.edge_id = o.edge_id and (edge.from_street is null or edge.to_street is null);

-- Lage der Teilstücke auf ihrer Kante
create table placed as
select
    c.edge_id,
    c.piece_id,
    c.dir,
    p.way_id,
    p.m_from,
    p.m_to,
    p.length_m
from chain as c
inner join piece as p on c.piece_id = p.piece_id
where c.edge_id in (select e.edge_id from edge as e);
create unique index on placed (piece_id);
create index on placed (way_id);
analyze placed;

-- Parkstreifen, an Kreuzungen geteilt
create table edge_strip as
with counted as (
    select
        segment_id,
        piece_id,
        count(*) as capacity
    from space_piece
    group by segment_id, piece_id
),

part as (
    select
        s.id as segment_id,
        p.edge_id,
        p.piece_id,
        q.length_m,
        s.capacity,
        s.geom,
        pg_temp.edge_side(s.side, p.dir) as side,
        s.end_m - s.start_m as span_m,
        greatest(p.m_from, least(s.start_m, s.end_m)) - s.start_m as a_m,
        least(p.m_to, greatest(s.start_m, s.end_m)) - s.start_m as b_m
    from strip_way as s
    inner join strip_piece as q on s.id = q.id
    inner join placed as p on q.piece_id = p.piece_id
),

cut as (
    select
        *,
        case
            when abs(span_m) < 0.01 then geom
            else
                st_linesubstring(
                    geom,
                    least(greatest(least(a_m / span_m, b_m / span_m), 0), 1),
                    least(greatest(greatest(a_m / span_m, b_m / span_m), 0), 1)
                )
        end as part_geom
    from part
)

select
    c.segment_id,
    c.edge_id,
    c.piece_id,
    c.side,
    r.start_m,
    r.end_m,
    c.length_m,
    c.part_geom as geom,
    case when c.capacity is not null then coalesce(k.capacity, 0) end as capacity
from cut as c
inner join edge as e on c.edge_id = e.edge_id
-- Entlang der ganzen Kante gemessen: Ein Streifen reicht oft über seinen OSM-Way hinaus.
cross join
    lateral (
        select
            min(st_linelocatepoint(e.geom, n.geom)) * e.length_m as start_m,
            max(st_linelocatepoint(e.geom, n.geom)) * e.length_m as end_m
        from st_dumppoints(st_segmentize(c.part_geom, 1)) as n
    ) as r
left join counted as k on c.segment_id = k.segment_id and c.piece_id = k.piece_id;
create index on edge_strip (edge_id, side);
analyze edge_strip;

create table edge_side as
with space as (
    select
        p.edge_id,
        s.capacity_source,
        s.position,
        s.restrictions,
        s.restrictions_temporary,
        core.parking_rule(s.management, s.restrictions) as parking_rule,
        pg_temp.edge_side(n.side, p.dir) as side
    from space_piece as n
    inner join placed as p on n.piece_id = p.piece_id
    inner join core.segment as s on n.segment_id = s.id
),

space_sum as (
    -- gezählt wie in api.statistics
    select
        edge_id,
        side,
        count(*) as capacity,
        count(*) filter (where capacity_source = 'estimated') as capacity_estimated,
        count(*) filter (where position in ('on_kerb', 'half_on_kerb')) as capacity_on_kerb,
        count(*) filter (where parking_rule = 'free') as capacity_rule_free,
        count(*) filter (where parking_rule = 'paid') as capacity_rule_paid,
        count(*) filter (where parking_rule = 'mixed') as capacity_rule_mixed,
        count(*) filter (where parking_rule = 'residents') as capacity_rule_residents,
        count(*) filter (where parking_rule = 'reserved') as capacity_rule_reserved,
        count(*) filter (where parking_rule = 'unknown') as capacity_rule_unknown,
        count(*) filter (
            where restrictions = '{}' and restrictions_temporary = '{}'
        ) as capacity_unrestricted,
        count(*) filter (
            where restrictions = '{}' and restrictions_temporary != '{}'
        ) as capacity_restricted_temporary,
        count(*) filter (where 'loading' = any(restrictions)) as capacity_loading,
        count(*) filter (
            where 'loading' = any(restrictions_temporary) and 'loading' != all(restrictions)
        ) as capacity_loading_temporary
    from space
    group by edge_id, side
),

kerb_sum as (
    select
        p.edge_id,
        pg_temp.edge_side(k.side, p.dir) as side,
        sum(p.length_m * abs(k.offset_m)) / sum(p.length_m) as offset_m,
        coalesce(sum(p.length_m) filter (where k.status != 'not_expected'), 0) as expected_m,
        coalesce(
            sum(p.length_m) filter (where k.status not in ('not_expected', 'unknown')), 0
        ) as recorded_m,
        coalesce(sum(p.length_m) filter (where k.status = 'no_parking'), 0) as no_parking_m
    from placed as p
    inner join core.kerb_line as k on p.way_id = k.way_id
    group by p.edge_id, pg_temp.edge_side(k.side, p.dir)
),

strip_sum as (
    select
        edge_id,
        side,
        sum(length_m) as parking_m
    from edge_strip
    group by edge_id, side
)

select
    e.edge_id,
    e.section_id,
    d.side,
    e.length_m,
    k.expected_m,
    k.recorded_m,
    k.no_parking_m,
    -- in Richtung der Linie gelesen
    case d.side when 'right' then e.from_street else e.to_street end as from_street,
    case d.side when 'right' then e.to_street else e.from_street end as to_street,
    (array['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'])[
        round(
            degrees(st_azimuth(st_startpoint(e.geom), st_endpoint(e.geom))) / 45
            + case d.side when 'right' then 2 else 6 end
        )::integer % 8
        + 1
    ] as compass,
    e.is_dual_carriageway and d.side = 'left' as is_median,
    coalesce(s.capacity, 0) as capacity,
    coalesce(s.capacity_estimated, 0) as capacity_estimated,
    coalesce(s.capacity_on_kerb, 0) as capacity_on_kerb,
    coalesce(s.capacity_rule_free, 0) as capacity_rule_free,
    coalesce(s.capacity_rule_paid, 0) as capacity_rule_paid,
    coalesce(s.capacity_rule_mixed, 0) as capacity_rule_mixed,
    coalesce(s.capacity_rule_residents, 0) as capacity_rule_residents,
    coalesce(s.capacity_rule_reserved, 0) as capacity_rule_reserved,
    coalesce(s.capacity_rule_unknown, 0) as capacity_rule_unknown,
    coalesce(s.capacity_unrestricted, 0) as capacity_unrestricted,
    coalesce(s.capacity_restricted_temporary, 0) as capacity_restricted_temporary,
    coalesce(s.capacity_loading, 0) as capacity_loading,
    coalesce(s.capacity_loading_temporary, 0) as capacity_loading_temporary,
    coalesce(t.parking_m, 0) as parking_m,
    -- Parkplätze liegen immer rechts der Linie, wie im ParkAPI-Leitfaden von MobiData BW.
    case d.side when 'right' then o.geom else st_reverse(o.geom) end as geom
from edge as e
cross join (values ('left'), ('right')) as d (side)
left join space_sum as s on e.edge_id = s.edge_id and d.side = s.side
left join kerb_sum as k on e.edge_id = k.edge_id and d.side = k.side
left join strip_sum as t on e.edge_id = t.edge_id and d.side = t.side
-- In engen Kurven zerfällt die versetzte Linie oder verschwindet: längstes Stück, sonst die Straße.
cross join
    lateral (
        select
            coalesce(
                (
                    select u.geom
                    from
                        st_dump(
                            st_linemerge(
                                st_offsetcurve(
                                    e.geom,
                                    case d.side when 'left' then k.offset_m else -k.offset_m end
                                )
                            )
                        ) as u
                    where st_geometrytype(u.geom) = 'ST_LineString' and st_length(u.geom) > 0
                    order by st_length(u.geom) desc
                    limit 1
                ),
                e.geom
            ) as geom
    ) as o
where not e.is_connector;
create index on edge_side (section_id);
analyze edge_side;
