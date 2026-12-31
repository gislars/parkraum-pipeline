-- Hindernisse im Parkstreifen (ADR 0012).
create table obstacle as
select
    i.osm_type,
    i.osm_id,
    i.kind,
    case when i.is_marked then p.obstacle_reach_m else p.facility_reach_m end as reach_m,
    case
        when st_dimension(i.geom) > 0 then p.obstacle_margin_m
        when i.kind = 'two_wheeler'
            then p.stand_width_m / 2 * least(
                greatest(ceil(coalesce(i.capacity, 1) / p.stand_capacity), 1), p.max_stands
            )
        else coalesce(o.radius_m, d.radius_m)
    end as radius_m,
    inside.area_key,
    local.geom
from input_obstacle as i
cross join param as p
inner join param_obstacle as d on d.kind = 'default'
left join param_obstacle as o on i.kind = o.kind
cross join lateral st_transform(i.geom, p.srid) as local (geom)
left join lateral (
    -- Was nur am Rand steht, liegt nicht in der Fläche.
    select a.area_key
    from parking_area as a
    where
        not a.is_point
        and st_intersects(a.geom_local, local.geom)
        and st_intersects(st_buffer(a.geom_local, -p.obstacle_margin_m), local.geom)
    order by a.is_double, a.area_key
    limit 1
) as inside on true;

analyze obstacle;

-- Gesperrte Stelle je Hindernis: am Bordstein der Straßenlinie oder am Streifen der
-- Parkfläche, in der es liegt.
create table obstacle_place as
with anchor as (
    select
        o.*,
        near.id as kerb_line_id
    from obstacle as o
    cross join
        lateral (
            select k.id
            from kerb_line as k
            inner join road as r on k.way_id = r.way_id
            where
                k.status = 'parking'
                and st_dwithin(k.geom, o.geom, o.reach_m)
                -- Nie über die Fahrbahn hinweg auf die andere Seite.
                and not st_intersects(st_shortestline(o.geom, k.geom), r.geom)
            order by st_distance(k.geom, o.geom), k.id
            limit 1
        ) as near
    where o.area_key is null
),

-- Längere Hindernisse reichen in den anschließenden Way hinein.
member as (
    select
        a.*,
        k.id as member_id,
        k.geom as kerb_geom
    from anchor as a
    cross join
        lateral (
            select a.kerb_line_id as id
            union
            select l.next_id from kerb_link as l
            where l.kerb_line_id = a.kerb_line_id
        ) as reached
    inner join kerb_line as k on reached.id = k.id
),

located as (
    select distinct on (m.osm_type, m.osm_id, v.path)
        m.osm_type,
        m.osm_id,
        m.kind,
        m.radius_m,
        m.member_id,
        v.path,
        st_closestpoint(m.kerb_geom, v.geom) as geom
    from member as m
    cross join lateral st_dumppoints(st_segmentize(m.geom, 0.5)) as v
    where st_dwithin(m.kerb_geom, v.geom, m.reach_m)
    order by m.osm_type, m.osm_id, v.path, st_distance(m.kerb_geom, v.geom), m.member_id
)

select
    member_id as kerb_line_id,
    null::bigint as strip_id,
    kind,
    st_buffer(st_convexhull(st_collect(geom order by path)), radius_m) as geom
from located
group by osm_type, osm_id, kind, member_id, radius_m
union all
select
    null,
    near.id,
    o.kind,
    st_buffer(
        st_convexhull(st_collect(st_closestpoint(near.geom, v.geom) order by v.path)), o.radius_m
    )
from obstacle as o
inner join parking_area as a on o.area_key = a.area_key
cross join
    lateral (
        select
            s.id,
            s.geom
        from strip as s
        where s.area_key = o.area_key
        order by st_distance(s.geom, o.geom), s.id
        limit 1
    ) as near
cross join lateral st_dumppoints(st_segmentize(o.geom, 0.5)) as v
where st_intersects(a.geom_local, v.geom)
group by o.osm_type, o.osm_id, o.kind, near.id, o.radius_m;
