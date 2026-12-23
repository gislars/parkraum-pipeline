-- Zusammenhängende Parkstreifen nach dem Ausstanzen, mit Kapazität.
create table segment as
with blocked as (
    select
        strip_id,
        -- Feste Reihenfolge, damit das Ergebnis bis auf die letzte Stelle gleich bleibt.
        st_union(geom order by geom) as geom
    from cutout
    group by strip_id
),

part as (
    select
        s.id as strip_id,
        s.area_id,
        s.capacity_group,
        s.orientation,
        s.capacity_tagged,
        d.geom,
        st_length(d.geom) as length_m,
        -- In engen Kurven kann ein Bordstein aus mehreren Linien bestehen.
        case
            when geometrytype(s.geom) = 'LINESTRING'
                then st_linelocatepoint(s.geom, st_startpoint(d.geom))
        end as start_at
    from strip as s
    left join blocked as b on s.id = b.strip_id
    cross join
        lateral st_dump(
            case when b.geom is null then s.geom else st_difference(s.geom, b.geom) end
        ) as d
),

usable as (
    select
        part.*,
        -- Streifen und Abschnitt in Zeichenrichtung ergeben eine dauerhafte Nummer.
        part.strip_id * 1000
        + row_number() over (partition by part.strip_id order by part.start_at, part.geom) as id,
        -- So viele Fahrzeuge passen tatsächlich hinein (ADR 0006).
        case
            when v.orientation is null then null
            -- Auf einer eigens eingezeichneten Fläche hat mindestens ein Fahrzeug Platz.
            when
                part.area_id is not null
                and part.length_m < v.footprint_m
                and count(*) over (partition by part.strip_id) = 1
                then 1
            when part.length_m < v.footprint_m then 0
            else floor((part.length_m - v.footprint_m) / v.spacing_m) + 1
        end::integer as capacity_estimated,
        part.capacity_tagged * part.length_m
        / sum(part.length_m) over (partition by part.capacity_group) as share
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
            partition by capacity_group
            order by share - floor(share) desc, id
        ) as remainder_rank,
        capacity_tagged - sum(floor(share)) over (partition by capacity_group) as remainder
    from usable
)

select
    id,
    strip_id,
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
create index on segment (strip_id);
create index on segment using gist (geom);
analyze segment;
