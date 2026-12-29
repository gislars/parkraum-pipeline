-- Alle Flächen, in denen nicht geparkt werden kann, mit ihrem Grund.
-- Eine neue Regel ist ein weiteres INSERT in diese Tabelle.
create table cutout (
    strip_id bigint not null,
    reason text not null
    check (reason in (
        'area_shape', 'crossing', 'driveway', 'junction', 'obstacle', 'parking_area', 'stop',
        'turning'
    )),
    -- genauere Art, nur bei Hindernissen, Haltestellen, Wendeplätzen und Umrissen
    kind text,
    geom geometry not null
);

-- Kreuzungen und Zufahrten: erst jeder Streifen mit jeder Straße, die er an einem Knoten trifft,
-- dann streicht jede Ausnahme ihre Paare. Was übrig bleibt, wird ausgestanzt.
create table strip_crossing as
select
    s.id as strip_id,
    s.geom as strip_geom,
    s.area_key,
    k.id as kerb_line_id,
    k.way_id,
    k.side,
    k.geom as kerb_geom,
    abs(k.offset_m) as kerb_m,
    greatest(abs(k.offset_m), abs(beside.offset_m)) as strip_m,
    j.id as junction_id,
    j.geom as junction_geom,
    own.road_geom,
    case k.side when 'left' then own_road.has_track_left else own_road.has_track_right end
        as has_cycle_track,
    other.way_id as other_id,
    other.is_service,
    other.away,
    other.geom,
    other.cycle_track_geom,
    other.road_geom as other_geom,
    -- Hier läuft die eigene Straße über den Knoten hinweg weiter.
    st_isclosed(own_road.geom) or not st_intersects(j.geom, st_boundary(own_road.geom))
        as is_passing
from junction_arm as own
inner join junction as j on own.junction_id = j.id
inner join junction_arm as other
    on own.junction_id = other.junction_id and own.way_id != other.way_id
inner join road as own_road on own.way_id = own_road.way_id
inner join kerb_line as k on own.way_id = k.way_id
-- Ist die eigene Straße kurz vor dem Knoten geteilt, gilt dasselbe für den Streifen dahinter.
inner join junction_member as jm on own.junction_id = jm.junction_id and own.way_id = jm.way_id
inner join kerb_line as beside
    on jm.member_id = beside.way_id and (k.side = beside.side) = (not jm.is_reversed)
inner join strip_kerb as sk on beside.id = sk.kerb_line_id
inner join strip as s
    on
        sk.strip_id = s.id
        and st_intersects(s.geom, coalesce(other.cycle_track_geom, other.geom))
left join kerb_line as before
    on
        jm.previous_id = before.way_id
        and (k.side = before.side) = (not jm.is_previous_reversed)
-- Ein eingezeichnetes Parkverbot an der Kreuzung zeigt schon genauer, wo das Parken beginnt.
-- Endet es noch auf der Fahrbahn der anderen Straße, hat die Teilung einen anderen Grund.
where
    before.status is distinct from 'no_parking'
    or st_dwithin(jm.split_geom, other.road_geom, other.kerb_m);

analyze strip_crossing (
    strip_id, kerb_line_id, way_id, side, other_id, junction_id, area_key, is_service,
    has_cycle_track, is_passing
);

-- Bei Parkflächen ist der Abstand zur Kreuzung schon eingezeichnet. Sie werden nur geteilt, wo eine
-- Zufahrt mitten hindurchführt.
delete from strip_crossing
where area_key is not null and not (is_service and st_intersects(strip_geom, other_geom));

-- Die eigene Fortsetzung hinter dem Ende des Ways ist keine kreuzende Straße.
create table kerb_continued as
select
    t.kerb_line_id,
    following.way_id,
    case when t.leaves_at_start then st_startpoint(r.geom) else st_endpoint(r.geom) end as geom
from kerb_through as t
inner join kerb_line as own on t.kerb_line_id = own.id
inner join road as r on own.way_id = r.way_id
inner join kerb_line as following on t.next_id = following.id;

analyze kerb_continued (kerb_line_id, way_id);

delete from strip_crossing as sc
using kerb_continued as c
where
    sc.kerb_line_id = c.kerb_line_id
    and sc.other_id = c.way_id
    and sc.junction_geom = c.geom;

-- Teilt sich nur die Fahrbahn, kreuzt niemand.
delete from strip_crossing as sc
using carriageway_split as cs
where
    sc.junction_id = cs.junction_id
    and sc.way_id = cs.way_id
    and sc.other_id = cs.other_id;

-- Endet die andere Straße hier und läuft die eigene weiter, bleibt die gegenüberliegende Seite
-- unberührt: Sie ist dort um mehr als die halbe Fahrbahn weiter entfernt.
delete from strip_crossing as sc
using kerb_line as facing
where
    sc.away is not null
    and (
        sc.is_passing
        or exists (
            select 1 from kerb_continued as c
            where c.kerb_line_id = sc.kerb_line_id and c.geom = sc.junction_geom
        )
    )
    and sc.way_id = facing.way_id
    and sc.side != facing.side
    and st_distance(sc.away, sc.kerb_geom) - st_distance(sc.away, facing.geom)
    > (sc.kerb_m + abs(facing.offset_m)) / 2;

-- Umschließt eine Parkfläche mehrere Zufahrten, liegt ihr Streifen auch am Bordstein der anderen.
-- Dann bleibt nur deren Einmündung frei, nicht der ganze Weg neben dem Streifen.
insert into cutout (strip_id, reason, geom)
select
    sc.strip_id,
    case when sc.is_service then 'driveway' else 'junction' end,
    case
        when
            sc.area_key is not null and exists (
                select 1 from strip_kerb as sk
                inner join kerb_line as k on sk.kerb_line_id = k.id
                where sk.strip_id = sc.strip_id and k.way_id = sc.other_id
            )
            then st_buffer(
                st_intersection(sc.strip_geom, sc.other_geom),
                greatest(r.kerb_left_m, r.kerb_right_m, p.min_driveway_radius_m)
            )
        else sc.geom
    end
from strip_crossing as sc
cross join param as p
inner join road as r on sc.other_id = r.way_id
where st_intersects(sc.strip_geom, sc.geom);

-- Feldwege, Feuerwehrzufahrten und Gehwege für Kfz bleiben frei wie eine Zufahrt, auch wenn der Way
-- der Straße kurz davor oder dahinter endet.
with opening as (
    select
        e.way_id,
        line.geom as line_geom,
        st_buffer(
            line.geom,
            greatest(e.width_m / 2, p.min_driveway_radius_m),
            'endcap=flat'
        ) as geom
    from input_entry as e
    cross join param as p
    cross join
        lateral (
            select
                st_intersection(
                    st_transform(e.geom, p.srid),
                    st_buffer(st_transform(e.node_geom, p.srid), p.junction_reach_m)
                ) as geom
        ) as line
),

reached as (
    select
        k.id as kerb_line_id,
        o.line_geom,
        o.geom
    from opening as o
    inner join kerb_line as k on o.way_id = k.way_id
    union
    select
        l.kerb_line_id,
        o.line_geom,
        o.geom
    from opening as o
    inner join kerb_line as k on o.way_id = k.way_id
    inner join kerb_link as l on k.id = l.next_id
)

insert into cutout (strip_id, reason, geom)
select distinct
    s.id,
    'driveway',
    r.geom
from reached as r
inner join strip_kerb as sk on r.kerb_line_id = sk.kerb_line_id
inner join strip as s on sk.strip_id = s.id
where st_intersects(s.geom, case when s.area_key is null then r.geom else r.line_geom end);

-- Vor der Kreuzung gilt neben einem Radweg der größere Abstand: rechts in Zeichenrichtung
-- der Straße, links entgegen. Geteilt wird, wo die andere Straße den Bordstein kreuzt.
insert into cutout (strip_id, reason, geom)
select
    c.strip_id,
    'junction',
    ahead.geom
from strip_crossing as c
cross join
    lateral (
        select
            st_linelocatepoint(
                c.road_geom,
                coalesce(
                    st_closestpoint(st_intersection(c.kerb_geom, c.other_geom), c.junction_geom),
                    c.junction_geom
                )
            ) as share
    ) as at
cross join
    lateral (
        select
            st_intersection(
                c.cycle_track_geom,
                st_buffer(
                    case c.side
                        when 'right' then st_linesubstring(c.road_geom, 0, at.share)
                        else st_linesubstring(c.road_geom, at.share, 1)
                    end,
                    c.strip_m + 1,
                    'endcap=flat'
                )
            ) as geom
    ) as ahead
where
    c.has_cycle_track
    and not c.is_service
    and c.area_key is null
    and st_intersects(c.strip_geom, ahead.geom);

-- Wo eine Parkfläche liegt, gilt sie und nicht der Streifen der Straßenlinie.
insert into cutout (strip_id, reason, geom)
select
    s.id,
    'parking_area',
    st_buffer(ak.geom, 0.5, 'endcap=flat')
from area_kerb as ak
inner join strip as s on ak.kerb_line_id = s.kerb_line_id and s.area_key is null
left join charging_place as own on s.id = own.strip_id
left join charging_place as other on ak.area_key = other.area_key
where
    -- Plätze an einer Ladesäule weichen erfassten Flächen, untereinander gilt die kleinere Nummer.
    own.strip_id is null or other.strip_id is null or other.strip_id < own.strip_id;

-- Querungen und Ampeln: Radius um den nächsten Punkt am Bordstein.
with hit as (
    select
        s.id,
        s.area_key,
        s.geom as strip_geom,
        coalesce(straight.kerb_geom, s.geom) as beside_geom,
        kerb_point.geom,
        -- So weit liegt der Streifen einer Parkfläche neben diesem Bordstein.
        abs(abs(k.offset_m) - abs(own.offset_m)) as shift_m,
        case
            when
                c.highway = 'traffic_signals'
                and c.signal_direction = case k.side when 'right' then 'forward' else 'backward' end
                then 'signal'
            when
                c.kerb_extension in ('both', k.side) or c.buffer_marking in ('both', k.side)
                then 'extension'
            when c.crossing = 'zebra' or c.crossing_ref = 'zebra' then 'zebra'
            when c.crossing = 'traffic_signals' then 'traffic_signals'
            when c.crossing = 'marked' then 'marked'
            when c.highway = 'crossing' then 'default'
        end as crossing_type
    from road as r
    cross join param as p
    inner join input_road as i on r.way_id = i.way_id
    inner join osm.crossing as c on st_dwithin(i.geom, c.geom, 1)
    cross join lateral st_transform(c.geom, p.srid) as point (geom)
    inner join kerb_line as k on r.way_id = k.way_id
    inner join strip_kerb as sk on k.id = sk.kerb_line_id
    inner join strip as s on sk.strip_id = s.id
    left join straight_strip as straight on s.id = straight.id
    inner join kerb_line as own on s.kerb_line_id = own.id
    cross join lateral st_closestpoint(k.geom, point.geom) as kerb_point (geom)
    where st_dwithin(r.geom, point.geom, 0.5)
)

insert into cutout (strip_id, reason, geom)
select
    h.id,
    'crossing',
    st_buffer(
        case when h.area_key is null then h.geom else st_closestpoint(h.strip_geom, h.geom) end,
        pc.radius_m
    )
from hit as h
inner join param_crossing as pc on h.crossing_type = pc.crossing_type
where
    h.area_key is null
    or (h.crossing_type != 'signal' and st_dwithin(h.beside_geom, h.geom, h.shift_m + 0.05));

-- Wendekreise und Wendeschleifen, nur im Way, der dort endet oder hindurchführt: Ein eigener
-- kurzer Way am Ende zeigt schon genauer, wo nicht geparkt wird.
insert into cutout (strip_id, reason, kind, geom)
select
    s.id,
    'turning',
    t.kind,
    kept.geom
from road as r
cross join param as p
inner join input_road as i on r.way_id = i.way_id
inner join osm.turning_place as t on st_dwithin(i.geom, t.geom, 1)
cross join lateral st_transform(t.geom, p.srid) as point (geom)
inner join kerb_line as k on r.way_id = k.way_id
inner join strip as s on k.id = s.kerb_line_id and s.area_key is null
cross join
    lateral (
        select
            st_buffer(
                st_closestpoint(k.geom, point.geom),
                case t.kind
                    when 'turning_loop' then p.turning_loop_radius_m
                    else p.turning_circle_radius_m
                end
            ) as geom
    ) as kept
where st_dwithin(r.geom, point.geom, 0.5) and st_intersects(s.geom, kept.geom);

-- Haltestellen, auch wenn der Way davor oder dahinter endet. Parkbuchten sind schon so
-- eingezeichnet, wie dort geparkt werden kann.
with reached as (
    select
        kerb_line_id,
        kind,
        geom
    from stop_place
    union all
    select
        l.kerb_line_id,
        sp.kind,
        sp.geom
    from stop_place as sp
    inner join kerb_link as l on sp.kerb_line_id = l.next_id
)

insert into cutout (strip_id, reason, kind, geom)
select distinct
    s.id,
    'stop',
    sp.kind,
    st_buffer(sp.geom, p.stop_clearance_m)
from reached as sp
cross join param as p
inner join strip as s
    on
        sp.kerb_line_id = s.kerb_line_id
        and s.area_key is null
        and s.position is distinct from 'street_side'
        and st_dwithin(s.geom, sp.geom, p.stop_clearance_m);

-- Hindernisse an der Straßenlinie, auch wenn der Way davor oder dahinter endet.
with reached as (
    select
        kerb_line_id,
        kind,
        geom
    from obstacle_place
    union
    select
        l.kerb_line_id,
        op.kind,
        op.geom
    from obstacle_place as op
    inner join kerb_link as l on op.kerb_line_id = l.next_id
)

insert into cutout (strip_id, reason, kind, geom)
select
    s.id,
    'obstacle',
    r.kind,
    r.geom
from reached as r
inner join strip as s on r.kerb_line_id = s.kerb_line_id and st_intersects(s.geom, r.geom)
where s.area_key is null;

insert into cutout (strip_id, reason, kind, geom)
select
    strip_id,
    'obstacle',
    kind,
    geom
from obstacle_place
where strip_id is not null;

-- Einschnitte und spitze Enden eingezeichneter Parkflächen, dort passt kein Fahrzeug hin.
insert into cutout (strip_id, reason, kind, geom)
select
    strip_id,
    'area_shape',
    kind,
    geom
from area_gap;

create index on cutout (strip_id);
analyze cutout (strip_id);
