-- Parkplätze, Garagen und einzelne Stellplätze abseits der Straße (ADR 0015).
create table lot_shape as
select
    i.osm_type,
    i.osm_id,
    i.is_output,
    l.kind,
    l.capacity,
    l.est_capacity,
    greatest(coalesce(l.levels, 1), 1) as levels,
    st_dimension(l.geom) = 2 as is_area,
    i.is_in_street_area,
    local.point,
    local.geom,
    st_area(local.geom) as area_m2
from input_lot as i
inner join osm.parking_lot as l on i.osm_type = l.osm_type and i.osm_id = l.osm_id
cross join param as p
cross join lateral st_makevalid(st_transform(l.geom, p.srid)) as valid (geom)
cross join lateral (
    select
        valid.geom,
        st_pointonsurface(valid.geom) as point
) as local;

create index on lot_shape using gist (geom);
-- Für die einzelnen Stellplätze je Parkplatz.
create index on lot_shape using gist (point) where kind = 'space';
analyze lot_shape;

create table lot as
with counted as (
    -- Doppelt Erfasstes zählt nur einmal, einzelne Stellplätze nur außerhalb von Parkplätzen.
    -- Was auf einer Parkfläche an der Straße liegt, zählt dort.
    select a.*
    from lot_shape as a
    cross join param as p
    where
        a.is_output
        and not a.is_in_street_area
        and not exists (
            select 1 from lot_shape as b
            where
                b.is_area
                and (b.osm_type, b.osm_id) != (a.osm_type, a.osm_id)
                and st_intersects(b.geom, a.geom)
                and case
                    when a.kind = 'space'
                        then
                            b.kind not in ('space', 'garage', 'carport')
                            and st_intersects(b.geom, a.point)
                    when b.kind != a.kind then false
                    when not a.is_area then true
                    else
                        (b.area_m2, b.osm_type, b.osm_id) > (a.area_m2, a.osm_type, a.osm_id)
                        and st_area(st_intersection(b.geom, a.geom))
                        > p.lot_overlap_share * a.area_m2
                end
        )
),

measured as (
    select
        c.*,
        mapped.capacity as mapped_capacity,
        coalesce(mapped.area_m2, 0) >= p.lot_mapped_share * c.area_m2 as is_mapped,
        case
            when c.is_area
                then
                    greatest(
                        greatest(floor(c.area_m2 * f.floors / s.area_m2), 1)
                        - coalesce(street.capacity, 0),
                        0
                    )
        end as estimated,
        -- Schätzung eines Mappers, zählt nur ohne `capacity` und eingezeichnete Stellplätze
        case
            when c.est_capacity is not null
                then greatest(c.est_capacity - coalesce(street.capacity, 0), 0)
        end as tag_estimated
    from counted as c
    cross join param as p
    cross join
        lateral (select case c.kind when 'multi_storey' then c.levels else 1 end as floors) as f
    left join param_lot_space as s
        on s.kind = case
            when c.kind != 'surface' then c.kind
            when c.area_m2 <= p.lot_small_m2 then 'surface_small'
            when c.area_m2 <= p.lot_medium_m2 then 'surface_medium'
            else 'surface_large'
        end
    -- Einzeln eingezeichnete Stellplätze auf dem Parkplatz.
    left join lateral (
        select
            sum(coalesce(i.capacity, i.est_capacity, 1)) as capacity,
            sum(i.area_m2) as area_m2
        from lot_shape as i
        where
            c.kind in ('surface', 'rooftop')
            and i.kind = 'space'
            and st_intersects(c.geom, i.point)
    ) as mapped on true
    -- Parkstreifen auf dem Parkplatz, meist an Zufahrtswegen, zählen schon als Segment.
    left join lateral (
        select
            round(
                sum(
                    g.capacity * st_length(st_intersection(g.geom, c.geom)) / g.length_m
                    order by g.id
                )
            ) as capacity
        from input_lot_road as r
        inner join kerb_line as k on r.way_id = k.way_id
        inner join strip as t on k.id = t.kerb_line_id
        inner join segment as g on t.id = g.strip_id
        where
            r.osm_type = c.osm_type and r.osm_id = c.osm_id
            and t.area_key is null
            and g.capacity > 0
            and st_intersects(g.geom, c.geom)
    ) as street on true
)

select
    osm_type,
    osm_id,
    area_m2,
    coalesce(
        capacity,
        case when mapped_capacity is not null and is_mapped then mapped_capacity end,
        tag_estimated,
        case when kind = 'space' then 1 else estimated end
    )::integer as capacity,
    case
        when capacity is not null then 'tag'
        when mapped_capacity is not null and is_mapped then 'spaces'
        when tag_estimated is not null then 'tag_estimated'
        when kind = 'space' then 'spaces'
        when estimated is not null then 'estimated'
    end as capacity_source
from measured;
