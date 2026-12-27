-- Ladesäulen am Parkstreifen, neben denen keine Ladeplätze erfasst sind. Der Streifen ist dort zum
-- Laden reserviert, sonst gelten seine Regeln weiter (ADR 0022).
create table charging_station as
select
    c.node_id,
    s.id as parent_id,
    s.kerb_line_id,
    case
        when c.capacity <= p.charging_max_capacity then c.capacity
        else p.charging_capacity
    end as capacity,
    v.spacing_m,
    v.footprint_m,
    longest.geom as kerb_geom,
    st_length(longest.geom) as kerb_m,
    st_linelocatepoint(longest.geom, local.geom) * st_length(longest.geom) as at_m
from input_charging as c
cross join param as p
cross join lateral st_transform(c.geom, p.srid) as local (geom)
cross join
    lateral (
        select k.id
        from kerb_line as k
        where not k.is_driveway and st_dwithin(k.geom, local.geom, p.point_reach_m)
        order by st_distance(k.geom, local.geom), k.id
        limit 1
    ) as near
inner join strip as s on near.id = s.kerb_line_id and s.area_key is null
inner join param_vehicle as v on s.orientation = v.orientation
cross join
    lateral (
        select part.geom
        from st_dump(s.geom) as part
        order by st_distance(part.geom, local.geom), part.path
        limit 1
    ) as longest
where
    -- Was schon reserviert oder verboten ist, bleibt es.
    core.parking_rule(s.management, s.restrictions) != 'reserved'
    -- Eigens erfasste Flächen und Stellplätze tragen ihre Regeln selbst.
    and not exists (
        select 1 from area_kerb as ak
        where
            ak.kerb_line_id = s.kerb_line_id
            and st_dwithin(ak.geom, st_closestpoint(longest.geom, local.geom), 0.05)
    );

-- Stehen Säulen so dicht, dass sich ihre Plätze überschneiden, liegen diese nebeneinander.
create table charging_place as
with reach as (
    select
        c.*,
        c.at_m - c.capacity * c.spacing_m / 2 as from_m,
        c.at_m + c.capacity * c.spacing_m / 2 as to_m
    from charging_station as c
),

marked as (
    select
        r.*,
        coalesce(r.from_m >= max(r.to_m) over (
            partition by r.parent_id, r.kerb_geom order by r.from_m, r.node_id
            rows between unbounded preceding and 1 preceding
        ), true) as is_first
    from reach as r
),

numbered as (
    select
        m.*,
        count(*) filter (where m.is_first) over (
            partition by m.parent_id, m.kerb_geom order by m.from_m, m.node_id
        ) as group_no
    from marked as m
),

grouped as (
    select
        min(node_id) as node_id,
        parent_id,
        kerb_line_id,
        kerb_geom,
        kerb_m,
        (min(from_m) + max(to_m)) / 2 as at_m,
        least(
            greatest(
                sum(capacity) * spacing_m,
                -- 1 cm mehr, damit durch Rundung kein Fahrzeug entfällt
                footprint_m + (sum(capacity) - 1) * spacing_m + 0.01
            ),
            kerb_m
        ) as length_m
    from numbered
    group by parent_id, kerb_line_id, kerb_geom, kerb_m, spacing_m, footprint_m, group_no
)

select
    g.node_id,
    g.parent_id,
    g.kerb_line_id,
    meta.object_key('N', g.node_id) as area_key,
    -- Dieselbe Nummer wie bei einem Stellplatz, der als Punkt erfasst ist.
    meta.object_key('N', g.node_id) * 2 + 2 as strip_id,
    st_linesubstring(
        g.kerb_geom, f.from_m / g.kerb_m, least((f.from_m + g.length_m) / g.kerb_m, 1)
    ) as geom
from grouped as g
cross join
    lateral (
        select greatest(least(g.at_m - g.length_m / 2, g.kerb_m - g.length_m), 0) as from_m
    ) as f;

insert into area_kerb (area_key, row_no, kerb_line_id, place, geom)
select
    area_key,
    1,
    kerb_line_id,
    0,
    geom
from charging_place;

-- Eine für die ganze Seite erfasste Kapazität teilen sich der Streifen und seine Ladeplätze.
insert into
    strip (
        id, capacity_group, cell_x, cell_y, is_output, kerb_line_id, node_id, row_no, position,
        orientation, capacity_tagged, fee, fee_conditional, access, zone, maxstay, restriction,
        restriction_conditional, access_conditional, maxstay_conditional, disabled, management,
        restrictions, restrictions_temporary, access_type, is_staggered, geom
    )
select
    c.strip_id,
    s.capacity_group,
    s.cell_x,
    s.cell_y,
    s.is_output,
    s.kerb_line_id,
    c.node_id,
    1,
    s.position,
    s.orientation,
    s.capacity_tagged,
    s.fee,
    s.fee_conditional,
    s.access,
    s.zone,
    s.maxstay,
    s.restriction,
    s.restriction_conditional,
    s.access_conditional,
    s.maxstay_conditional,
    s.disabled,
    s.management,
    array['charging'] || s.restrictions,
    s.restrictions_temporary,
    s.access_type,
    false,
    c.geom
from charging_place as c
inner join strip as s on c.parent_id = s.id;

insert into strip_kerb (strip_id, kerb_line_id)
select
    strip_id,
    kerb_line_id
from charging_place;

analyze area_kerb (area_key, row_no, kerb_line_id);
analyze strip (
    id, kerb_line_id, area_key, row_no, is_output, orientation, position, capacity_group,
    capacity_tagged
);
analyze strip_kerb;
