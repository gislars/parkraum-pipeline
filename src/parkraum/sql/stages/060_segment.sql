-- Zusammenhängende Parkstreifen nach dem Ausstanzen, mit Kapazität.
create table part as
with blocked as (
    select
        strip_id,
        -- Feste Reihenfolge, damit das Ergebnis bis auf die letzte Stelle gleich bleibt.
        st_union(geom order by geom) as geom
    from cutout
    group by strip_id
),

piece as (
    select
        s.id as strip_id,
        s.kerb_line_id,
        s.area_key,
        s.capacity_group,
        s.orientation,
        s.capacity_tagged,
        d.geom,
        st_length(d.geom) as length_m,
        -- In engen Kurven kann ein Bordstein aus mehreren Linien bestehen.
        case when geometrytype(s.geom) = 'LINESTRING' then s.geom end as strip_geom
    from strip as s
    left join blocked as b on s.id = b.strip_id
    cross join
        lateral st_dump(
            case when b.geom is null then s.geom else st_difference(s.geom, b.geom) end
        ) as d
)

select
    p.*,
    f.start_at,
    p.strip_id * 1000
    + row_number() over (partition by p.strip_id order by f.start_at, p.geom) as part_id,
    coalesce(
        st_dwithin(st_startpoint(p.geom), st_startpoint(p.strip_geom), 0.05), false
    ) as reaches_start,
    coalesce(
        st_dwithin(st_endpoint(p.geom), st_endpoint(p.strip_geom), 0.05), false
    ) as reaches_end
from piece as p
cross join
    lateral (select st_linelocatepoint(p.strip_geom, st_startpoint(p.geom)) as start_at) as f
where p.length_m > 0.05;

alter table part add primary key (part_id);
create index on part (strip_id);
analyze part (part_id, strip_id, reaches_start, reaches_end);

-- Wo ein Streifen hinter dem Ende des Ways gleich weitergeht (ADR 0013).
create table part_link as
with strip_side as not materialized (
    select
        id,
        kerb_line_id,
        orientation,
        -- Nur Streifen mit gleichen Regeln zählen gemeinsam. Neue Regeln auch in meta.strip_chain
        -- eintragen, das diese Ways lädt.
        row(
            position, fee, fee_conditional, access, access_conditional, zone, maxstay,
            maxstay_conditional, restriction, restriction_conditional, disabled, management,
            restrictions, restrictions_temporary, access_type, is_staggered
        ) as rules
    from strip
    where area_key is null and capacity_tagged is null
)

select
    a.part_id,
    t.leaves_at_start,
    b.part_id as next_id,
    t.enters_at_start
from kerb_through as t
inner join strip_side as own on t.kerb_line_id = own.kerb_line_id
inner join strip_side as following on t.next_id = following.kerb_line_id
inner join part as a
    on
        own.id = a.strip_id
        and case when t.leaves_at_start then a.reaches_start else a.reaches_end end
inner join part as b
    on
        following.id = b.strip_id
        and case when t.enters_at_start then b.reaches_start else b.reaches_end end
where own.orientation = following.orientation and own.rules is not distinct from following.rules;

create index on part_link (part_id);
analyze part_link;

-- Verbundene Abschnitte der Reihe nach, vom Ende mit der kleineren Nummer aus.
create table chain as
with recursive walk as (
    select
        p.part_id as chain_id,
        e.enters_at_start as begins_at_start,
        p.part_id,
        e.enters_at_start,
        1 as place
    from part as p
    cross join (values (true), (false)) as e (enters_at_start)
    where
        not exists (
            select 1 from part_link as l
            where l.part_id = p.part_id and l.leaves_at_start = e.enters_at_start
        )
    union all
    select
        w.chain_id,
        w.begins_at_start,
        l.next_id,
        l.enters_at_start,
        w.place + 1
    from walk as w
    inner join part_link as l on w.part_id = l.part_id and w.enters_at_start != l.leaves_at_start
)

select distinct on (part_id)
    part_id,
    chain_id,
    enters_at_start,
    place
from walk
order by part_id asc, chain_id asc, begins_at_start desc;

-- Ringe haben kein Ende, dort beginnt die Zählung beim Abschnitt mit der kleinsten Nummer.
insert into chain (part_id, chain_id, enters_at_start, place)
with recursive walk as (
    select
        p.part_id as chain_id,
        p.part_id,
        true as enters_at_start,
        1 as place
    from part as p
    where
        not exists (
            select 1 from chain as c
            where c.part_id = p.part_id
        )
    union all
    select
        w.chain_id,
        l.next_id,
        l.enters_at_start,
        w.place + 1
    from walk as w
    inner join part_link as l on w.part_id = l.part_id and w.enters_at_start != l.leaves_at_start
    where l.next_id != w.chain_id
)

select distinct on (part_id)
    part_id,
    chain_id,
    enters_at_start,
    place
from walk
order by part_id, chain_id;

create table segment as
with measured as (
    select
        p.*,
        not c.enters_at_start as is_reversed,
        s.is_staggered,
        -- Hier passt auch bei ungenauem Umriss kein Auto hin. Motorräder brauchen weniger Platz.
        coalesce(
            shape.depth_m < limits.area_min_depth_m
            and not 'vehicle_restriction' = any(s.restrictions || s.restrictions_temporary),
            false
        ) as is_too_narrow,
        -- Was hinter die Kante einer schrägen Fläche ragt, gibt dem Fahrzeug dort Platz, je Ende
        -- zur Hälfte. Neben einer Aussparung fehlt dieser Platz (ADR 0035).
        least(coalesce(s.overhang_m, 0), v.footprint_m - v.spacing_m / 2)
        * (p.reaches_start::integer + p.reaches_end::integer) / 2 as overhang_m,
        v.footprint_m,
        v.spacing_m,
        space.length_m as area_length_m,
        space.space_m,
        space.is_single,
        -- Versetzt zählt links jedes erste, rechts jedes zweite Fahrzeug (ADR 0017).
        first_strip.id % 8 as first_place,
        coalesce(sum(p.length_m) over before_part, 0) as from_m,
        sum(p.length_m) over up_to_part as to_m,
        sum(p.length_m) over whole_chain as chain_m
    from part as p
    inner join chain as c on p.part_id = c.part_id
    inner join strip as s on p.strip_id = s.id
    inner join part as first_part on c.chain_id = first_part.part_id
    inner join strip as first_strip on first_part.strip_id = first_strip.id
    left join area_shape as shape on p.strip_id = shape.strip_id
    left join area_space as space on p.strip_id = space.strip_id
    left join param_vehicle as v on p.orientation = v.orientation
    cross join param as limits
    window
        before_part as (
            partition by c.chain_id order by c.place
            rows between unbounded preceding and 1 preceding
        ),
        up_to_part as (
            partition by c.chain_id order by c.place
            rows between unbounded preceding and current row
        ),
        whole_chain as (
            partition by c.chain_id order by c.place
            rows between unbounded preceding and unbounded following
        )
),

counted as (
    select
        m.*,
        -- So viele Fahrzeuge passen in den ganzen Streifen (ADR 0006).
        case
            when m.chain_m + m.overhang_m < m.footprint_m then 0
            else floor((m.chain_m + m.overhang_m - m.footprint_m) / m.spacing_m) + 1
        end as chain_capacity
    from measured as m
    cross join param as p
    where m.chain_m >= p.min_segment_m
),

-- Eingezeichnete Flächen: Jedes freie Stück zählt für sich, gerundet. Zusammen sind sie höchstens
-- so lang wie die Fläche. Liegt sie am Stück, gilt ihre eigene Länge (ADR 0040).
in_area as (
    select
        c.*,
        floor(
            case
                when count(*) over in_strip = 1 then c.area_length_m
                else c.length_m * least(c.area_length_m / sum(c.length_m) over in_strip, 1)
            end / c.space_m + 0.5
        ) as area_places,
        row_number() over (
            partition by c.strip_id order by c.length_m desc, c.start_at asc, c.geom asc
        ) = 1 as is_longest
    from counted as c
    window in_strip as (partition by c.strip_id)
),

usable as (
    select
        c.*,
        -- Streifen und Abschnitt in Zeichenrichtung ergeben eine dauerhafte Nummer.
        c.strip_id * 1000
        + row_number() over (partition by c.strip_id order by c.start_at, c.geom) as id,
        case
            when c.is_staggered then c.first_place + 2 * taken.first_no else n.first_no
        end as first_no,
        c.is_staggered::integer + 1 as every,
        case
            when c.footprint_m is null then null
            when c.is_too_narrow then 0
            when c.space_m is not null and (c.is_single or sum(c.area_places) over in_strip = 0)
                then c.is_longest::integer
            when c.space_m is not null then c.area_places
            -- Auf einer eigens eingezeichneten Fläche hat mindestens ein Fahrzeug Platz.
            when
                c.area_key is not null
                and c.length_m < c.footprint_m
                and count(*) over (partition by c.strip_id) = 1
                then 1
            when c.is_staggered then taken.last_no - taken.first_no
            else n.last_no - n.first_no
        end::integer as capacity_estimated,
        c.capacity_tagged * c.length_m
        / sum(c.length_m) over (partition by c.capacity_group) as share
    from in_area as c
    -- Jedes Fahrzeug zählt zu dem Abschnitt, in dem seine Mitte liegt.
    cross join
        lateral (
            select
                ceil(c.from_m * c.chain_capacity / c.chain_m + 0.5) - 1 as first_no,
                ceil(c.to_m * c.chain_capacity / c.chain_m + 0.5) - 1 as last_no
        ) as n
    -- Dieselben Nummern, gezählt nur unter den versetzt stehenden Fahrzeugen.
    cross join
        lateral (
            select
                ceil((n.first_no - c.first_place) / 2.0) as first_no,
                ceil((n.last_no - c.first_place) / 2.0) as last_no
        ) as taken
    window in_strip as (partition by c.strip_id)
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
),

final as (
    select
        ranked.*,
        coalesce(
            (floor(share) + (remainder_rank <= remainder)::integer)::integer,
            capacity_estimated
        ) as capacity
    from ranked
)

select
    id,
    strip_id,
    length_m,
    capacity,
    -- auch bei erfasster Kapazität, zum Vergleich
    capacity_estimated,
    case
        when
            capacity_tagged is not null
            and area_key in (
                select a.area_key from parking_area as a
                where a.capacity is null
            )
            then 'tag_estimated'
        when capacity_tagged is not null then 'tag'
        when capacity_estimated is not null then 'estimated'
    end as capacity_source,
    is_reversed,
    -- Mitte des ersten Fahrzeugs und Abstand zum nächsten, in Laufrichtung des Streifens.
    case
        when capacity_tagged is not null or area_key is not null
            then length_m / nullif(capacity, 0) / 2
        else (first_no + 0.5) * chain_m / nullif(chain_capacity, 0) - from_m
    end as first_m,
    case
        when capacity_tagged is not null or area_key is not null then length_m / nullif(capacity, 0)
        else every * chain_m / nullif(chain_capacity, 0)
    end as step_m,
    geom
from final;

alter table segment add primary key (id);
create index on segment (strip_id);
create index on segment using gist (geom);
analyze segment (id, strip_id, capacity);

-- Reststücke ohne Platz für ein Fahrzeug, die an kein anderes Segment grenzen. Ob nebenan ein
-- Fahrzeug steht, zählt nicht: Das kann vom fernen Ende eines verbundenen Streifens abhängen.
-- Nachbarn aus anderen Kacheln zählen auch nicht: Sie fehlen, wenn diese nicht im Stapel sind.
alter table segment add column is_remnant boolean not null default false;
update segment as s
set is_remnant = true
where
    s.capacity = 0
    and not exists (
        select 1 from segment as o
        inner join strip as own on own.id = s.strip_id
        inner join strip as other on o.strip_id = other.id
        where
            o.id != s.id
            and st_dwithin(o.geom, s.geom, (select p.remnant_gap_m from param as p))
            and (other.cell_x, other.cell_y) = (own.cell_x, own.cell_y)
    );

-- Berechnete Anzahl je Parkfläche, zum Vergleich mit der erfassten. Nur wenn die Form der Fläche
-- allein sie bestimmt: nicht bei zwei Reihen, breiteren Behindertenparkplätzen oder einer Zufahrt.
create table area_estimate as
select
    s.area_key,
    -- Ist die ganze Fläche länger, liegt sie nur teilweise an der Straße.
    st_length(s.geom) / p.area_straight_share as comparable_m,
    i.length_m,
    i.tightest_m,
    i.widest_m,
    i.widest_in_row_m,
    -- Einzelne Plätze sind oft Reste neben längeren Reihen.
    s.orientation = 'parallel' or i.depth_m >= p.capacity_min_depth_m as is_deep_enough,
    s.orientation = 'parallel' as is_parallel,
    sum(g.capacity_estimated) as capacity
from strip as s
inner join segment as g on s.id = g.strip_id
inner join parking_area as a on s.area_key = a.area_key
inner join area_shape as m on s.id = m.strip_id
inner join area_space as i on s.id = i.strip_id
inner join param_strip_width as w on s.orientation = w.orientation
cross join param as p
where
    not a.is_for_disabled
    and m.depth_m between p.area_min_depth_m and p.double_row_depth * w.width_m
    and not exists (
        select 1 from cutout as c
        where c.strip_id = s.id and c.reason != 'area_shape'
    )
group by
    s.id, s.area_key, s.geom, s.orientation, p.area_straight_share, p.capacity_min_depth_m,
    i.length_m, i.depth_m, i.tightest_m, i.widest_m, i.widest_in_row_m;

create index on area_estimate (area_key);
