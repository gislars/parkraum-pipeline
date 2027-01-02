-- Alle Parkstreifen vor dem Ausstanzen: entlang der Straßenlinie oder aus einer
-- separat erfassten Parkfläche. Ab hier werden beide gleich behandelt (ADR 0009).
create table parking_area as
select
    i.area_key,
    a.osm_type,
    a.osm_id,
    a.osm_type = 'N' as is_point,
    i.cell_x,
    i.cell_y,
    i.is_output,
    a.position,
    a.location,
    a.orientation,
    case when a.capacity <= p.street_max_capacity then a.capacity end as capacity,
    -- Schätzung eines Mappers, zählt nur ohne `capacity` (ADR 0040)
    case when a.est_capacity <= p.street_max_capacity then a.est_capacity end as est_capacity,
    a.restrictions || a.restrictions_temporary
    && array['disabled', 'disabled_private'] as is_for_disabled,
    a.disabled,
    a.fee,
    a.fee_conditional,
    a.access,
    a.zone,
    a.maxstay,
    a.restriction,
    a.restriction_conditional,
    a.access_conditional,
    a.maxstay_conditional,
    a.management,
    a.restrictions,
    a.restrictions_temporary,
    a.access_type,
    a.operator_type,
    a.street_name,
    -- Private Flächen und Taxistände belegen Platz, zählen aber nicht als Parkraum.
    a.access is distinct from 'private' and not a.is_taxi_rank and not double.is_double
        as is_counted,
    -- Von übereinanderliegenden Flächen zählt eine andere.
    double.is_double,
    a.is_space,
    st_transform(a.geom, p.srid) as geom_local
from input_area as i
inner join osm.parking_area as a on i.osm_type = a.osm_type and i.osm_id = a.osm_id
cross join param as p
cross join
    lateral (
        select count(*) > 0 as is_double
        from input_area_double as d
        where d.osm_type = i.osm_type and d.osm_id = i.osm_id
    ) as double;

alter table parking_area add primary key (area_key);
create index on parking_area using gist (geom_local);
analyze parking_area;

create index on road using gist (geom);

-- Nächster Bordstein je Fläche. Liegt eine andere Fahrbahn dazwischen, gehört er zur Gegenseite
-- und zählt nur, wenn kein anderer in Reichweite ist (ADR 0009).
create table area_anchor as
select
    a.area_key,
    1 as row_no,
    near.id as kerb_line_id
from parking_area as a
cross join param as p
cross join lateral (
    select k.id
    from kerb_line as k
    inner join road as r on k.way_id = r.way_id
    cross join lateral st_shortestline(st_centroid(a.geom_local), r.geom) as way_there (geom)
    where
        st_dwithin(
            k.geom, a.geom_local, case when a.is_point then p.point_reach_m else p.area_reach_m end
        )
    order by
        exists (
            select 1 from road as between_road
            where
                between_road.way_id != r.way_id
                and not between_road.is_service
                and not between_road.under_construction
                and st_crosses(between_road.geom, way_there.geom)
        ),
        st_distance(k.geom, st_centroid(a.geom_local)),
        k.id
    limit 1
) as near;

-- Führt die nächste Straße quer an der Fläche vorbei oder durch sie hindurch, zählt die
-- Straße an ihrer langen Seite, wenn dort `parking=separate` steht (ADR 0034).
create table area_across as
-- Erst jeder Fläche ihre Straße geben, dann messen, sonst misst der Plan jede an jeder Straße.
with own as materialized (
    select
        a.area_key,
        a.geom_local,
        coalesce(a.orientation, 'parallel') as orientation,
        st_centroid(a.geom_local) as center,
        r.way_id,
        r.geom as road_geom
    from area_anchor as n
    inner join parking_area as a on n.area_key = a.area_key
    inner join kerb_line as k on n.kerb_line_id = k.id
    inner join road as r on k.way_id = r.way_id
    where not a.is_point and k.status is distinct from 'separate'
)

select
    own.area_key,
    own.geom_local,
    own.way_id,
    own.center,
    long_side.azimuth
from own
cross join param as p
inner join param_strip_width as w on own.orientation = w.orientation
cross join
    lateral (
        select
            st_length(d.geom) as length_m,
            st_azimuth(st_startpoint(d.geom), st_endpoint(d.geom)) as azimuth
        from st_dumpsegments(st_exteriorring(st_orientedenvelope(own.geom_local))) as d
        order by st_length(d.geom) desc, d.path
        limit 1
    ) as long_side
where
    abs(
        sin(meta.azimuth_beside(own.road_geom, own.center) - long_side.azimuth)
    ) >= p.area_turn_min_cosine
    -- Sonst wäre die lange Seite womöglich die Tiefe von einem oder zwei Stellplätzen.
    and st_area(own.geom_local) / long_side.length_m >= p.area_row_min_depth * w.width_m
    and long_side.length_m * p.area_straight_share > w.width_m;

analyze area_across (area_key);

create table area_beside as
select
    a.area_key,
    s.id as kerb_line_id,
    a.way_id as across_id,
    o.way_id,
    st_distance(s.geom, a.center) as distance_m,
    st_shortestline(a.center, s.geom) as way_there
from area_across as a
cross join param as p
inner join kerb_line as s
    on st_dwithin(s.geom, a.geom_local, p.area_reach_m) and a.way_id != s.way_id
inner join road as o on s.way_id = o.way_id
where
    s.status = 'separate'
    -- Endet sie schon vor der Fläche, liegt sie nicht neben ihr.
    and st_linelocatepoint(o.geom, a.center) not in (0, 1)
    and abs(cos(meta.azimuth_beside(o.geom, a.center) - a.azimuth)) >= p.area_turn_min_cosine;

analyze area_beside (area_key);

update area_anchor as n
set kerb_line_id = better.kerb_line_id
from (
    select distinct on (b.area_key)
        b.area_key,
        b.kerb_line_id
    from area_beside as b
    -- Weder auf ihrer anderen Seite noch hinter einer weiteren Fahrbahn.
    where not exists (
        select 1 from road as between_road
        where
            between_road.way_id != b.across_id
            and (between_road.way_id = b.way_id or not between_road.is_service)
            and not between_road.under_construction
            and st_intersects(between_road.geom, b.way_there)
    )
    order by b.area_key, b.distance_m, b.kerb_line_id
) as better
where n.area_key = better.area_key;

-- Liegt kein Bordstein in Reichweite, zählt auch ein entfernterer mit `parking=separate`. Kein
-- anderer Weg darf näher sein: Sonst gehört die Fläche eher zu einer Zufahrt (ADR 0034).
insert into area_anchor (area_key, row_no, kerb_line_id)
select
    a.area_key,
    1,
    near.id
from parking_area as a
cross join param as p
cross join lateral st_centroid(a.geom_local) as center (geom)
cross join
    lateral (
        select
            k.id,
            k.way_id,
            st_distance(r.geom, center.geom) as road_m
        from kerb_line as k
        inner join road as r on k.way_id = r.way_id
        where k.status = 'separate' and st_dwithin(k.geom, a.geom_local, p.area_name_reach_m)
        order by st_distance(k.geom, center.geom), k.id
        limit 1
    ) as near
where
    not a.is_point
    and not exists (
        select 1 from area_anchor as n
        where n.area_key = a.area_key
    )
    and not exists (
        select 1 from input_area_unrated as u
        where u.area_key = a.area_key
    )
    and not exists (
        select 1 from road as o
        where
            o.way_id != near.way_id
            and st_dwithin(o.geom, center.geom, near.road_m)
            and st_distance(o.geom, center.geom) < near.road_m
    );

-- Zufahrten haben ohne eigene Parktags keinen Bordstein. Liegt eine Parkfläche an keiner anderen
-- Straße, zählt sie an der nächsten Zufahrt (ADR 0009). Die Hilfslinien dafür gelten nur für diese
-- Flächen: Welche es gibt, hängt davon ab, welche Kacheln gerade gerechnet werden.
create table driveway_area as
select
    a.area_key,
    a.geom_local,
    case when a.is_point then p.point_reach_m else p.area_reach_m end as reach_m
from parking_area as a
cross join param as p
where
    not exists (
        select 1 from area_anchor as n
        where n.area_key = a.area_key
    )
    and not exists (
        select 1 from input_area_on_lot as l
        where l.area_key = a.area_key
    )
    and not exists (
        select 1 from input_area_unrated as u
        where u.area_key = a.area_key
    );

insert into kerb_line (id, way_id, side, status, is_staggered, offset_m, is_driveway, geom)
select
    r.way_id * 2 + (s.side = 'right')::integer,
    r.way_id,
    s.side,
    'not_expected',
    false,
    s.offset_m,
    true,
    line.geom
from road as r
cross join
    lateral (values ('left', r.kerb_left_m), ('right', -r.kerb_right_m)) as s (side, offset_m)
cross join lateral st_linemerge(st_offsetcurve(r.geom, s.offset_m)) as line (geom)
where
    r.is_service
    and not r.under_construction
    and not st_isempty(line.geom)
    and not exists (
        select 1 from kerb_line as k
        where k.way_id = r.way_id
    )
    and exists (
        select 1 from driveway_area as a
        where st_dwithin(a.geom_local, r.geom, a.reach_m + greatest(r.kerb_left_m, r.kerb_right_m))
    );

analyze kerb_line;

insert into area_anchor (area_key, row_no, kerb_line_id)
select
    a.area_key,
    1,
    near.id
from driveway_area as a
cross join
    lateral (
        select k.id
        from kerb_line as k
        where k.is_driveway and st_dwithin(k.geom, a.geom_local, a.reach_m)
        order by st_distance(k.geom, st_centroid(a.geom_local)), k.id
        limit 1
    ) as near;

-- An welchem Bordstein es hinter dem Ende eines Ways geradeaus weitergeht.
create table kerb_link as
with way_end as (
    select
        r.way_id,
        e.is_start,
        e.geom,
        e.inward
    from road as r
    cross join lateral (
        values
            (true, st_startpoint(r.geom), st_azimuth(st_pointn(r.geom, 1), st_pointn(r.geom, 2))),
            (false, st_endpoint(r.geom), st_azimuth(st_pointn(r.geom, -1), st_pointn(r.geom, -2)))
    ) as e (is_start, geom, inward)
)

select distinct on (own.id, o.is_start)
    own.id as kerb_line_id,
    o.is_start as leaves_at_start,
    following.id as next_id,
    f.is_start as enters_at_start
from way_end as o
cross join param as p
inner join way_end as f on o.geom = f.geom and o.way_id != f.way_id
inner join kerb_line as own on o.way_id = own.way_id
inner join kerb_line as following
    on
        f.way_id = following.way_id
        -- Treffen zwei Anfänge oder zwei Enden zusammen, tauschen links und rechts.
        and (own.side = following.side) = (o.is_start != f.is_start)
        -- Hilfslinien an Zufahrten setzen nur einander fort.
        and own.is_driveway = following.is_driveway
where cos(o.inward - f.inward) < -p.straight_min_cosine
order by own.id, o.is_start, cos(o.inward - f.inward), following.id;

create index on kerb_link (kerb_line_id);
analyze kerb_link;

-- Wo sich zwei Bordsteine gegenseitig fortsetzen. An einer Gabelung ist das nur der
-- geradeste Ast.
create table kerb_through as
select
    l.kerb_line_id,
    l.leaves_at_start,
    l.next_id,
    l.enters_at_start
from kerb_link as l
inner join kerb_link as back
    on
        l.next_id = back.kerb_line_id
        and l.enters_at_start = back.leaves_at_start
        and l.kerb_line_id = back.next_id
        and l.leaves_at_start = back.enters_at_start;

create index on kerb_through (kerb_line_id);
analyze kerb_through;

-- Auf dem Mittelstreifen zusätzlich der Bordstein gegenüber, falls dort zwei Reihen liegen.
insert into area_anchor (area_key, row_no, kerb_line_id)
select
    a.area_key,
    2,
    opposite.id
from area_anchor as n
inner join parking_area as a on n.area_key = a.area_key
inner join kerb_line as own on n.kerb_line_id = own.id
cross join param as p
cross join lateral st_centroid(a.geom_local) as center (geom)
cross join
    lateral (
        select k.id
        from kerb_line as k
        where
            st_dwithin(k.geom, a.geom_local, p.area_reach_m)
            and k.is_driveway = own.is_driveway
            and cos(
                st_azimuth(center.geom, st_closestpoint(k.geom, center.geom))
                - st_azimuth(center.geom, st_closestpoint(own.geom, center.geom))
            ) < -p.opposite_min_cosine
        order by st_distance(k.geom, center.geom), k.id
        limit 1
    ) as opposite
where a.location = 'median' and not a.is_point;

-- Straße der Fläche, wenn es nicht die am nächsten Bordstein ist (ADR 0034). Der Streifen bleibt
-- dort, nur die Angaben zur Straße wechseln: Die andere hat neben ihr oft keinen Bordstein.
create table area_street as
select
    a.area_key,
    better.id as kerb_line_id
from parking_area as a
cross join param as p
inner join area_anchor as n on a.area_key = n.area_key and n.row_no = 1
inner join kerb_line as own on n.kerb_line_id = own.id
inner join road as own_road on own.way_id = own_road.way_id
cross join lateral st_centroid(a.geom_local) as center (geom)
cross join
    lateral (
        select k.id
        from kerb_line as k
        inner join road as r on k.way_id = r.way_id
        cross join
            lateral (
                select
                    coalesce(r.name = a.street_name, false) as is_named,
                    k.status = 'separate' and own.status is distinct from 'separate'
                    and not a.is_point as is_tagged,
                    st_distance(k.geom, center.geom)
                    <= st_distance(own.geom, center.geom) + p.area_tie_m as is_tied
            ) as match
        where
            not k.is_driveway
            and st_dwithin(k.geom, a.geom_local, p.area_name_reach_m)
            and r.name is distinct from own_road.name
            -- Zwei der drei Merkmale müssen für die andere Straße sprechen.
            and match.is_named::integer + match.is_tagged::integer + match.is_tied::integer >= 2
            and not st_crosses(own_road.geom, st_shortestline(center.geom, r.geom))
        order by match.is_named desc, st_distance(k.geom, center.geom) asc, k.id asc
        limit 1
    ) as better
where own_road.name is distinct from a.street_name or a.street_name is null;

-- Fehlt `orientation`, ist eine Fläche nur dann zum Längsparken da, wenn sie dafür flach genug ist.
-- Sonst gilt die Angabe am Way, ohne sie Querparken (ADR 0043). Mittelstreifen haben oft zwei Reihen,
-- Lastwagen und Busse sind breiter.
create table area_assumed as
-- Nur für diese wenigen Flächen, die Suche nach dem Kreis ist teuer.
with missing as materialized (
    select
        a.area_key,
        a.position,
        2 * (st_maximuminscribedcircle(a.geom_local)).radius as depth_m
    from parking_area as a
    where
        not a.is_point
        and a.location is distinct from 'median'
        and not 'vehicle_restriction' = any(a.restrictions || a.restrictions_temporary)
        and exists (
            select 1 from osm.tag_issue as i
            where
                i.osm_type = a.osm_type
                and i.osm_id = a.osm_id
                and i.code = 'orientation_assumed'
        )
)

select
    m.area_key,
    m.depth_m,
    coalesce(tagged.orientation, 'perpendicular') as orientation,
    -- Seite des Ways, von der die Angabe stammt
    tagged.side
from missing as m
cross join param as p
inner join area_anchor as n on m.area_key = n.area_key and n.row_no = 1
left join area_street as named on m.area_key = named.area_key
left join
    lateral (
        select
            k.orientation,
            k.side
        from kerb_line as k
        where
            k.id = coalesce(named.kerb_line_id, n.kerb_line_id)
            and k.status = 'parking'
            -- Gegen Längsparken spricht die Tiefe. Steht es am Way, kann es eine andere Reihe meinen,
            -- etwa die auf der Fahrbahn neben einer Parkbucht. Auch darf es dort nicht selbst nur
            -- angenommen sein: Mit eigener Anzahl am Way ist das nicht zu erkennen.
            and (
                k.orientation in ('diagonal', 'perpendicular')
                or k.orientation = 'parallel'
                and k.position = m.position
                and k.capacity_tagged is null
                and not exists (
                    select 1 from osm.tag_issue as i
                    where
                        i.osm_type = 'W'
                        and i.osm_id = k.way_id
                        and i.side = k.side
                        and i.code = 'orientation_assumed'
                )
            )
    ) as tagged on true
-- Tiefere Flächen haben mehrere Reihen, dafür gilt weiter der Streifen.
where m.depth_m >= p.area_assumed_max_m and m.depth_m < p.area_max_depth_m;

update parking_area as a
set orientation = s.orientation
from area_assumed as s
where a.area_key = s.area_key;

-- Schräge Stellplätze ragen hinter das Ende der Kante an der Straße hinaus. Hat die Fläche vier Ecken
-- und ist gegenüber etwa gleich lang, zählt deshalb nur diese Kante, sonst die ganze Ausdehnung
-- (ADR 0035).
create table area_edge as
with ring_part as (
    select
        a.area_key,
        d.path[1] as part_no,
        d.geom,
        st_azimuth(st_startpoint(d.geom), st_endpoint(d.geom)) as azimuth
    from parking_area as a
    cross join param as p
    cross join
        lateral st_dumpsegments(
            st_exteriorring(st_simplify(a.geom_local, p.area_straight_m))
        ) as d
    where a.orientation = 'diagonal' and geometrytype(a.geom_local) = 'POLYGON'
),

turned as (
    select
        r.*,
        cos(
            r.azimuth - coalesce(
                lag(r.azimuth) over (partition by r.area_key order by r.part_no),
                first_value(r.azimuth) over (partition by r.area_key order by r.part_no desc)
            )
        ) < p.area_turn_min_cosine as is_corner
    from ring_part as r
    cross join param as p
),

numbered as (
    select
        t.*,
        count(*) filter (where t.is_corner)
            over (partition by t.area_key order by t.part_no) as corner_no,
        count(*) filter (where t.is_corner) over (partition by t.area_key) as corners
    from turned as t
),

-- Der Umriss beginnt irgendwo: Was vor der ersten Ecke liegt, gehört zur letzten Seite.
side as (
    select
        area_key,
        corner_no % 4 as side_no,
        st_linemerge(st_collect(geom order by part_no)) as geom
    from numbered
    where corners = 4
    group by area_key, corner_no % 4
),

-- Je Bordstein und Paar gegenüberliegender Seiten: Richtung zur Straße und Abstand.
compared as (
    select
        n.area_key,
        n.row_no,
        s.side_no,
        s.geom,
        st_length(s.geom) as length_m,
        st_length(o.geom) as opposite_m,
        chord.azimuth,
        abs(cos(chord.azimuth - beside.azimuth)) as along_road,
        st_distance(r.geom, st_lineinterpolatepoint(s.geom, 0.5)) as road_m
    from area_anchor as n
    inner join side as s on n.area_key = s.area_key
    inner join side as o on s.area_key = o.area_key and (s.side_no + 2) % 4 = o.side_no
    inner join kerb_line as k on n.kerb_line_id = k.id
    inner join road as r on k.way_id = r.way_id
    cross join
        lateral (
            select st_azimuth(st_startpoint(s.geom), st_endpoint(s.geom)) as azimuth
        ) as chord
    cross join
        lateral meta.azimuth_beside(
            r.geom, st_lineinterpolatepoint(s.geom, 0.5)
        ) as beside (azimuth)
),

facing as (
    select distinct on (area_key, row_no) *
    from (
        select
            c.*,
            sum(along_road) over (partition by area_key, row_no, side_no % 2) as pair_along
        from compared as c
    ) as rated
    order by area_key asc, row_no asc, pair_along desc, road_m asc, side_no asc
)

select
    f.area_key,
    f.row_no,
    f.geom,
    -- So weit ragt die Fläche insgesamt über die Kante hinaus.
    extent.area_m - extent.edge_m as overhang_m
from facing as f
inner join parking_area as a on f.area_key = a.area_key
cross join param as p
cross join
    lateral (
        select
            max(ahead.m) - min(ahead.m) as area_m,
            max(ahead.m) filter (where v.is_edge)
            - min(ahead.m) filter (where v.is_edge) as edge_m
        from (
            select
                false as is_edge,
                (st_dumppoints(a.geom_local)).geom
            union all
            select
                true as is_edge,
                (st_dumppoints(f.geom)).geom
        ) as v
        cross join
            lateral (
                select st_x(v.geom) * sin(f.azimuth) + st_y(v.geom) * cos(f.azimuth) as m
            ) as ahead
    ) as extent
where
    f.along_road >= p.area_turn_min_cosine
    and f.length_m >= p.min_segment_m
    and least(f.length_m, f.opposite_m)
    >= p.area_straight_share * greatest(f.length_m, f.opposite_m);

analyze area_edge;

-- Abschnitt des Bordsteins neben jeder Fläche. Reicht sie über das Ende eines Ways
-- hinaus, geht es am anschließenden Way weiter. Für schräge Flächen gibt es ihn zweimal: für die
-- Kante an der Straße und für die ganze Fläche.
create table area_section as
with recursive chain as (
    select
        area_key,
        row_no,
        kerb_line_id,
        0 as place,
        d.step,
        d.step = -1 as leaves_at_start,
        0::double precision as gap
    from area_anchor
    cross join (values (1), (-1)) as d (step)
    where
        area_key in (
            select a.area_key from parking_area as a
            where not a.is_point
        )
    union all
    select
        c.area_key,
        c.row_no,
        l.next_id,
        c.place + c.step,
        c.step,
        not l.enters_at_start,
        -- So weit liegt die Fläche vom entferntesten Übergang auf dem Weg weg.
        greatest(
            c.gap,
            st_distance(
                a.geom_local,
                case when c.leaves_at_start then st_startpoint(r.geom) else st_endpoint(r.geom) end
            )
        )
    from chain as c
    inner join kerb_link as l
        on c.kerb_line_id = l.kerb_line_id and c.leaves_at_start = l.leaves_at_start
    inner join kerb_line as k on l.next_id = k.id
    inner join kerb_line as own on c.kerb_line_id = own.id
    inner join road as r on own.way_id = r.way_id
    inner join parking_area as a on c.area_key = a.area_key
    cross join param as p
    where st_dwithin(k.geom, a.geom_local, p.area_reach_m) and abs(c.place) < 10
),

-- An einem Ring führen beide Richtungen zum selben Bordstein. Es zählt die, deren
-- Übergang näher an der Fläche liegt.
member as (
    select distinct on (c.area_key, c.row_no, c.kerb_line_id)
        c.area_key,
        c.row_no,
        c.kerb_line_id,
        c.place,
        c.leaves_at_start = (c.step = 1) as is_reversed,
        r.geom as road_geom,
        beside.geom
    from chain as c
    inner join parking_area as a on c.area_key = a.area_key
    inner join kerb_line as k on c.kerb_line_id = k.id
    inner join road as r on k.way_id = r.way_id
    -- Von mehreren Stücken eines Bordsteins zählt das, neben dem die Fläche am längsten liegt.
    cross join
        lateral (
            select d.geom
            from st_dump(k.geom) as d
            order by
                case when st_numgeometries(k.geom) > 1 then (
                    select max(at.share) - min(at.share)
                    from st_dumppoints(a.geom_local) as v
                    cross join lateral st_linelocatepoint(d.geom, v.geom) as at (share)
                ) * st_length(d.geom) end desc,
                st_length(d.geom) desc,
                d.path
            limit 1
        ) as beside
    where c.place != 0 or c.step = 1
    order by c.area_key, c.row_no, c.kerb_line_id, c.gap, abs(c.place), c.place
),

shape as (
    select
        area_key,
        row_no,
        true as is_edge,
        geom
    from area_edge
    union all
    select
        n.area_key,
        n.row_no,
        false,
        a.geom_local
    from area_anchor as n
    inner join parking_area as a on n.area_key = a.area_key
    where not a.is_point
),

-- Jeder Punkt der Fläche zählt nur für den nächsten Way. Sonst lägen an Knicken
-- Abschnitte doppelt.
located as (
    select distinct on (m.area_key, m.row_no, s.is_edge, v.path)
        m.*,
        s.is_edge,
        st_linelocatepoint(m.geom, v.geom) as fraction
    from member as m
    inner join shape as s on m.area_key = s.area_key and m.row_no = s.row_no
    cross join lateral st_dumppoints(st_segmentize(s.geom, 0.5)) as v
    order by
        m.area_key, m.row_no, s.is_edge, v.path, st_distance(m.road_geom, v.geom), abs(m.place),
        m.place
)

select
    area_key,
    row_no,
    is_edge,
    kerb_line_id,
    place,
    case
        when is_reversed then st_reverse(st_linesubstring(geom, min(fraction), max(fraction)))
        else st_linesubstring(geom, min(fraction), max(fraction))
    end as geom
from located
group by area_key, row_no, is_edge, kerb_line_id, place, is_reversed, geom
having (max(fraction) - min(fraction)) * st_length(geom) > 0.05;

-- Bleibt von der Kante am Bordstein zu wenig, etwa am Ende der Straße, zählt die ganze Fläche.
delete from area_edge as e
using param as p
where
    p.min_segment_m > (
        select coalesce(sum(st_length(s.geom)), 0)
        from area_section as s
        where s.area_key = e.area_key and s.row_no = e.row_no and s.is_edge
    );

create table area_kerb as
select
    s.area_key,
    s.row_no,
    s.kerb_line_id,
    s.place,
    s.geom
from area_section as s
left join area_edge as e on s.area_key = e.area_key and s.row_no = e.row_no
where s.is_edge = (e.area_key is not null);

-- Eine zweite Reihe gibt es nur, wenn der Mittelstreifen tief genug dafür ist.
delete from area_kerb as ak
using parking_area as a, param as p, param_strip_width as w
where
    ak.row_no = 2
    and ak.area_key = a.area_key
    and w.orientation = coalesce(a.orientation, 'parallel')
    and st_area(a.geom_local) < p.double_row_depth * w.width_m * (
        select sum(st_length(first_row.geom))
        from area_kerb as first_row
        where first_row.area_key = ak.area_key and first_row.row_no = 1
    );

-- Ein Punkt belegt so viel Bordstein, wie seine Fahrzeuge brauchen. Ohne eigene Angabe
-- stehen sie wie im Parkstreifen, in dem er liegt (ADR 0016).
create table point_place as
select
    a.area_key,
    n.kerb_line_id,
    shape.orientation,
    longest.geom as kerb_geom,
    st_length(longest.geom) as kerb_m,
    st_linelocatepoint(longest.geom, a.geom_local) * st_length(longest.geom) as at_m,
    least(
        greatest(coalesce(a.capacity, a.est_capacity, 1), 1)
        * case when a.is_for_disabled then d.length_m else v.spacing_m end,
        st_length(longest.geom)
    ) as length_m
from parking_area as a
inner join area_anchor as n on a.area_key = n.area_key
inner join kerb_line as k on n.kerb_line_id = k.id
cross join
    lateral (select coalesce(a.orientation, k.orientation, 'parallel') as orientation) as shape
inner join param_vehicle as v on shape.orientation = v.orientation
inner join param_disabled_space as d on shape.orientation = d.orientation
cross join
    lateral (
        select part.geom
        from st_dump(k.geom) as part
        order by st_distance(part.geom, a.geom_local), part.path
        limit 1
    ) as longest
where
    a.is_point
    -- Neben einer eingezeichneten Parkfläche ist derselbe Platz gemeint.
    and not exists (
        select 1 from area_kerb as ak
        where
            ak.kerb_line_id = n.kerb_line_id
            and st_dwithin(ak.geom, st_closestpoint(longest.geom, a.geom_local), 0.05)
    );

insert into area_kerb (area_key, row_no, kerb_line_id, place, geom)
select
    pp.area_key,
    1,
    pp.kerb_line_id,
    0,
    st_linesubstring(
        pp.kerb_geom, f.from_m / pp.kerb_m, least((f.from_m + pp.length_m) / pp.kerb_m, 1)
    )
from point_place as pp
-- Am Ende des Ways rückt der Platz so weit herein, dass er ganz darauf liegt.
cross join
    lateral (
        select greatest(least(pp.at_m - pp.length_m / 2, pp.kerb_m - pp.length_m), 0) as from_m
    ) as f;

create index on area_kerb (area_key);
analyze area_kerb (area_key, row_no, kerb_line_id);

create table strip as
with piece as (
    select
        ak.area_key,
        ak.row_no,
        ak.place,
        ak.geom,
        shifted.geom as line,
        st_linelocatepoint(shifted.geom, st_startpoint(ak.geom)) as start_at,
        st_linelocatepoint(shifted.geom, st_endpoint(ak.geom)) as end_at
    from area_kerb as ak
    inner join area_anchor as n on ak.area_key = n.area_key and ak.row_no = n.row_no
    inner join kerb_line as own on n.kerb_line_id = own.id
    inner join kerb_line as k on ak.kerb_line_id = k.id
    inner join road as r on k.way_id = r.way_id
    -- Liegt der Bordstein am nächsten Way anders, bleibt der Streifen trotzdem im selben
    -- Abstand zur Straße. Sonst zählte der seitliche Sprung als Parklänge.
    left join lateral (
        select d.geom
        from
            st_dump(
                st_linemerge(st_offsetcurve(r.geom, sign(k.offset_m) * abs(own.offset_m)))
            ) as d
        where abs(abs(k.offset_m) - abs(own.offset_m)) > 0.01
        order by st_length(d.geom) desc, d.path
        limit 1
    ) as shifted on true
),

line as (
    select
        area_key,
        row_no,
        st_makeline(
            case
                when line is null then geom
                when start_at <= end_at then st_linesubstring(line, start_at, end_at)
                else st_reverse(st_linesubstring(line, end_at, start_at))
            end
            order by place
        ) as geom
    from piece
    group by area_key, row_no
),

source as (
    select
        -- Dauerhaft gleiche Nummern: Way links 0, rechts 1, Fläche 2 und 3 je Reihe,
        -- Relation 4 und 5, Punkt 6.
        r.way_id * 8 + (k.side = 'right')::integer as id,
        r.way_id * 8 + (k.side = 'right')::integer as capacity_group,
        r.cell_x,
        r.cell_y,
        r.is_output,
        k.id as kerb_line_id,
        null::bigint as area_key,
        null::bigint as area_id,
        null::bigint as node_id,
        1 as row_no,
        k.position,
        k.orientation,
        -- Bei versetztem Parken ist die Kapazität so erfasst, als stünden beide Seiten voll.
        case
            when k.is_staggered then (k.capacity_tagged + (k.side = 'left')::integer) / 2
            else k.capacity_tagged
        end as capacity_tagged,
        k.fee,
        k.fee_conditional,
        k.access,
        k.zone,
        k.maxstay,
        k.restriction,
        k.restriction_conditional,
        k.access_conditional,
        k.maxstay_conditional,
        k.disabled,
        k.management,
        k.restrictions,
        k.restrictions_temporary,
        k.access_type,
        null::text as operator_type,
        k.is_staggered,
        0::double precision as overhang_m,
        k.geom
    from kerb_line as k
    inner join road as r on k.way_id = r.way_id
    where k.status = 'parking' and r.is_computed
    union all
    select
        code.base + n.row_no - 1,
        -- Eine erfasste Kapazität gilt für beide Reihen einer Fläche zusammen.
        code.base,
        a.cell_x,
        a.cell_y,
        a.is_output,
        n.kerb_line_id,
        a.area_key,
        case a.osm_type when 'W' then a.osm_id when 'R' then -a.osm_id end,
        case when a.is_point then a.osm_id end,
        n.row_no,
        a.position,
        coalesce(pp.orientation, a.orientation),
        coalesce(a.capacity, a.est_capacity),
        a.fee,
        a.fee_conditional,
        a.access,
        a.zone,
        a.maxstay,
        a.restriction,
        a.restriction_conditional,
        a.access_conditional,
        a.maxstay_conditional,
        a.disabled,
        a.management,
        a.restrictions,
        a.restrictions_temporary,
        a.access_type,
        a.operator_type,
        false,
        coalesce(e.overhang_m, 0),
        l.geom
    from line as l
    inner join area_anchor as n on l.area_key = n.area_key and l.row_no = n.row_no
    inner join parking_area as a on l.area_key = a.area_key
    cross join
        lateral (
            select a.area_key * 2 + 2 as base
        ) as code
    left join point_place as pp on l.area_key = pp.area_key
    left join area_edge as e on l.area_key = e.area_key and l.row_no = e.row_no
    where a.is_counted and a.is_output
)

select * from source;

alter table strip add primary key (id);
analyze strip (
    id, kerb_line_id, area_key, row_no, is_output, orientation, position, capacity_group,
    capacity_tagged
);

-- Bordsteine, an denen ein Streifen liegt.
create table strip_kerb as
select
    s.id as strip_id,
    s.kerb_line_id
from strip as s
where s.area_key is null
union
select
    s.id,
    ak.kerb_line_id
from strip as s
inner join area_kerb as ak on s.area_key = ak.area_key and s.row_no = ak.row_no;

create index on strip_kerb (kerb_line_id);
analyze strip_kerb;

-- Parkflächen neben Straßenseiten mit `separate`, nur für die Meldung fehlender Parkflächen.
-- In schmalen Straßen reicht der Umkreis bis zur anderen Seite, deshalb zählt der nähere Bordstein.
create table separate_area as
select
    k.id as kerb_line_id,
    a.geom_local as geom
from kerb_line as k
cross join param as p
inner join parking_area as a on st_dwithin(a.geom_local, k.geom, p.area_reach_m)
where
    k.status = 'separate'
    and not exists (
        select 1 from kerb_line as opposite
        where
            opposite.way_id = k.way_id
            and opposite.side != k.side
            and st_distance(opposite.geom, a.geom_local) < st_distance(k.geom, a.geom_local)
    );

-- Auch zugeordnete Flächen, die weiter entfernt liegen.
insert into separate_area (kerb_line_id, geom)
select
    n.kerb_line_id,
    a.geom_local
from area_anchor as n
inner join parking_area as a on n.area_key = a.area_key
inner join kerb_line as k on n.kerb_line_id = k.id
where k.status = 'separate';

create index on separate_area (kerb_line_id);
analyze separate_area (kerb_line_id);
