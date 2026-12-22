-- Zusammenhängende Parkstreifen nach dem Ausstanzen, mit Kapazität.
create table segment as
with blocked as (
    select
        kerb_line_id,
        st_union(geom) as geom
    from cutout
    group by kerb_line_id
),

part as (
    select
        k.id as kerb_line_id,
        k.orientation,
        k.capacity_tagged,
        d.geom,
        st_length(d.geom) as length_m
    from kerb_line as k
    left join blocked as b on k.id = b.kerb_line_id
    cross join
        lateral st_dump(
            case when b.geom is null then k.geom else st_difference(k.geom, b.geom) end
        ) as d
    where k.status = 'parking'
),

usable as (
    select
        part.*,
        row_number() over (order by part.kerb_line_id, part.geom) as id,
        -- So viele Fahrzeuge passen tatsächlich hinein (ADR 0006).
        case
            when v.orientation is null then null
            when part.length_m < v.footprint_m then 0
            else floor((part.length_m - v.footprint_m) / v.spacing_m) + 1
        end::integer as capacity_estimated,
        part.capacity_tagged * part.length_m
        / sum(part.length_m) over (partition by part.kerb_line_id) as share
    from part
    cross join param as p
    left join param_vehicle as v on part.orientation = v.orientation
    where part.length_m >= p.min_segment_m
),

ranked as (
    -- Erfasste Kapazität nach Länge verteilen; die größten Reste werden aufgerundet,
    -- damit die Summe genau dem Tag entspricht.
    select
        usable.*,
        row_number() over (
            partition by kerb_line_id
            order by share - floor(share) desc, id
        ) as remainder_rank,
        capacity_tagged - sum(floor(share)) over (partition by kerb_line_id) as remainder
    from usable
)

select
    id,
    kerb_line_id,
    length_m,
    coalesce(
        (floor(share) + (remainder_rank <= remainder)::integer)::integer,
        capacity_estimated
    ) as capacity,
    case
        when capacity_tagged is not null then 'tag'
        when capacity_estimated is not null then 'estimated'
    end as capacity_source,
    geom
from ranked;

alter table segment add primary key (id);
create index on segment (kerb_line_id);
create index on segment using gist (geom);
analyze segment;
