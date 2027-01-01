-- Tauscht das Netz dieser Region aus.
-- `network_row` sind die Zeilen, die die Karte zeigt. Der Zeitpunkt der Berechnung zählt nicht mit.
create view network_row as
select
    hash_record(jsonb_populate_record(s, '{"calculated_at": null}')) as hash,
    s.geom
from core.street_section as s
inner join target_region as t on s.region = t.name;

create table old_network_row as
select
    r.hash,
    r.geom
from network_row as r;

delete from core.street_section
where region in (select t.name from target_region as t);
delete from core.street_section_side
where region in (select t.name from target_region as t);
delete from core.network_node
where region in (select t.name from target_region as t);
delete from core.network_strip
where region in (select t.name from target_region as t);
delete from core.network_edge
where region in (select t.name from target_region as t);

insert into
    core.street_section (
        region,
        id,
        name,
        highway,
        is_highway_mixed,
        from_street,
        to_street,
        from_junction_id,
        to_junction_id,
        from_geom,
        to_geom,
        is_dual_carriageway,
        length_m,
        coverage_percent,
        parking_m,
        capacity_per_100_m,
        capacity_median,
        capacity,
        capacity_estimated,
        capacity_on_kerb,
        capacity_rule_free,
        capacity_rule_paid,
        capacity_rule_mixed,
        capacity_rule_residents,
        capacity_rule_reserved,
        capacity_rule_unknown,
        capacity_unrestricted,
        capacity_restricted_temporary,
        capacity_loading,
        capacity_loading_temporary,
        calculated_at,
        geom
    )
select
    t.name as region,
    k.key as id,
    m.name,
    h.highway,
    h.is_highway_mixed,
    -- Die längste Kante reicht nicht immer bis zu beiden Kreuzungen.
    coalesce(m.from_street, case when g.is_joined then f.names end) as from_street,
    coalesce(m.to_street, case when g.is_joined then b.names end) as to_street,
    k.from_junction_id,
    k.to_junction_id,
    st_transform(k.from_geom, 4326) as from_geom,
    st_transform(k.to_geom, 4326) as to_geom,
    g.is_dual_carriageway,
    g.length_m,
    s.coverage_percent,
    s.parking_m,
    round((100 * s.capacity / g.length_m)::numeric, 1) as capacity_per_100_m,
    s.capacity_median,
    s.capacity,
    s.capacity_estimated,
    s.capacity_on_kerb,
    s.capacity_rule_free,
    s.capacity_rule_paid,
    s.capacity_rule_mixed,
    s.capacity_rule_residents,
    s.capacity_rule_reserved,
    s.capacity_rule_unknown,
    s.capacity_unrestricted,
    s.capacity_restricted_temporary,
    s.capacity_loading,
    s.capacity_loading_temporary,
    now() as calculated_at,
    st_transform(g.geom, 4326) as geom
from target_region as t
cross join (
    select
        e.section_id,
        -- Nach dem größeren Teil: Die Karte zeichnet den ganzen Abschnitt in einer Breite.
        coalesce(sum(e.length_m) filter (where e.is_dual_carriageway) / 2, 0)
        > coalesce(sum(e.length_m) filter (where not e.is_dual_carriageway), 0)
            as is_dual_carriageway,
        count(*) > count(distinct r.run_id)
        or bool_or(
            e.from_junction_id in (select c.junction_id from continued as c)
            or e.to_junction_id in (select c.junction_id from continued as c)
        ) as is_joined,
        -- Bei zwei Fahrbahnen zählt die Straße nur einmal.
        sum(e.length_m / case when e.is_dual_carriageway then 2 else 1 end) as length_m,
        st_multi(
            case
                when count(*) = 1 or bool_or(e.is_dual_carriageway)
                    then st_collect(e.geom order by e.length_m desc, e.edge_id asc)
                else st_linemerge(st_collect(e.geom order by e.length_m desc, e.edge_id asc))
            end
        ) as geom
    from edge as e
    inner join edge_run as r on e.edge_id = r.edge_id
    where not e.is_connector
    group by e.section_id
) as g
inner join (
    -- Es gilt der Straßentyp mit der größten Länge.
    select distinct on (section_id)
        section_id,
        highway,
        count(*) over (partition by section_id) > 1 as is_highway_mixed
    from edge
    where not is_connector
    group by section_id, highway
    order by section_id asc, sum(length_m) desc, highway asc
) as h on g.section_id = h.section_id
inner join (
    select
        section_id,
        round((100 * sum(recorded_m) / nullif(sum(expected_m), 0))::numeric, 1) as coverage_percent,
        sum(parking_m) as parking_m,
        coalesce(sum(capacity) filter (where is_median), 0) as capacity_median,
        sum(capacity) as capacity,
        sum(capacity_estimated) as capacity_estimated,
        sum(capacity_on_kerb) as capacity_on_kerb,
        sum(capacity_rule_free) as capacity_rule_free,
        sum(capacity_rule_paid) as capacity_rule_paid,
        sum(capacity_rule_mixed) as capacity_rule_mixed,
        sum(capacity_rule_residents) as capacity_rule_residents,
        sum(capacity_rule_reserved) as capacity_rule_reserved,
        sum(capacity_rule_unknown) as capacity_rule_unknown,
        sum(capacity_unrestricted) as capacity_unrestricted,
        sum(capacity_restricted_temporary) as capacity_restricted_temporary,
        sum(capacity_loading) as capacity_loading,
        sum(capacity_loading_temporary) as capacity_loading_temporary
    from edge_side
    group by section_id
) as s on g.section_id = s.section_id
inner join section_key as k on g.section_id = k.section_id
inner join section_main as x on g.section_id = x.section_id
inner join edge as m on x.edge_id = m.edge_id
cross join
    lateral (
        select string_agg(j.name, ' / ' order by j.name) as names
        from junction_street as j
        where j.junction_id = k.from_junction_id and j.name is distinct from m.name
    ) as f
cross join
    lateral (
        select string_agg(j.name, ' / ' order by j.name) as names
        from junction_street as j
        where j.junction_id = k.to_junction_id and j.name is distinct from m.name
    ) as b;

insert into
    core.street_section_side (
        region,
        id,
        street_section_id,
        edge_id,
        side,
        compass,
        is_median,
        from_street,
        to_street,
        length_m,
        coverage_percent,
        parking_m,
        no_parking_m,
        capacity,
        capacity_estimated,
        capacity_on_kerb,
        capacity_rule_free,
        capacity_rule_paid,
        capacity_rule_mixed,
        capacity_rule_residents,
        capacity_rule_reserved,
        capacity_rule_unknown,
        capacity_unrestricted,
        capacity_restricted_temporary,
        capacity_loading,
        capacity_loading_temporary,
        geom
    )
select
    t.name as region,
    k.key || case when (s.side = 'right') = k.is_ascending then '-R' else '-L' end as id,
    n.key as street_section_id,
    k.key as edge_id,
    s.side,
    s.compass,
    s.is_median,
    s.from_street,
    s.to_street,
    s.length_m,
    round((100 * s.recorded_m / nullif(s.expected_m, 0))::numeric, 1) as coverage_percent,
    s.parking_m,
    coalesce(s.no_parking_m, 0) as no_parking_m,
    s.capacity,
    s.capacity_estimated,
    s.capacity_on_kerb,
    s.capacity_rule_free,
    s.capacity_rule_paid,
    s.capacity_rule_mixed,
    s.capacity_rule_residents,
    s.capacity_rule_reserved,
    s.capacity_rule_unknown,
    s.capacity_unrestricted,
    s.capacity_restricted_temporary,
    s.capacity_loading,
    s.capacity_loading_temporary,
    st_transform(s.geom, 4326) as geom
from target_region as t
cross join edge_side as s
-- Die Seite zählt vom kleineren zum größeren Knoten, damit sie eine umgedrehte Linie übersteht.
inner join edge_key as k on s.edge_id = k.edge_id
inner join section_key as n on s.section_id = n.section_id;

insert into
    core.network_edge (
        region,
        id,
        street_section_id,
        name,
        highway,
        from_node_id,
        to_node_id,
        from_street,
        to_street,
        is_oneway,
        is_dual_carriageway,
        is_connector,
        length_m,
        capacity,
        capacity_left,
        capacity_right,
        lane_width_min_m,
        way_ids,
        geom
    )
select
    t.name as region,
    k.key as id,
    n.key as street_section_id,
    e.name,
    e.highway,
    e.from_node as from_node_id,
    e.to_node as to_node_id,
    e.from_street,
    e.to_street,
    e.is_oneway,
    e.is_dual_carriageway,
    e.is_connector,
    e.length_m,
    e.capacity,
    e.capacity_left,
    e.capacity - e.capacity_left as capacity_right,
    e.lane_width_min_m,
    e.way_ids,
    st_transform(e.geom, 4326) as geom
from target_region as t
cross join edge as e
inner join edge_key as k on e.edge_id = k.edge_id
left join section_key as n on e.section_id = n.section_id;

insert into
    core.network_node (
        region,
        id,
        junction_id,
        kind,
        arms,
        geom
    )
select
    t.name as region,
    b.node_id as id,
    c.junction_id,
    b.kind,
    b.arms,
    st_transform(b.geom, 4326) as geom
from target_region as t
cross join break_node as b
inner join crossing as c on b.node_id = c.node_id
where b.node_id in (
    select e.from_node from edge as e
    union
    select e.to_node from edge as e
);

insert into
    core.network_strip (
        region,
        edge_id,
        segment_id,
        side,
        start_m,
        end_m,
        length_m,
        capacity,
        geom
    )
select
    t.name as region,
    k.key as edge_id,
    s.segment_id,
    s.side,
    s.start_m,
    s.end_m,
    s.length_m,
    s.capacity,
    st_transform(s.geom, 4326) as geom
from target_region as t
cross join edge_strip as s
inner join edge_key as k on s.edge_id = k.edge_id;

-- Sonst plant PostgreSQL die Abfragen der Karte ohne Statistik, bis Autovacuum sie nachholt.
analyze core.street_section;
analyze core.street_section_side;
analyze core.network_node;
analyze core.network_edge;
analyze core.network_strip;
