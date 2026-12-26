-- Alle Flächen, in denen nicht geparkt werden kann, mit ihrem Grund.
-- Eine neue Regel ist ein weiteres INSERT in diese Tabelle.
create table cutout (
    strip_id bigint not null,
    reason text not null
    check (reason in (
        'crossing', 'driveway', 'junction', 'obstacle', 'parking_area', 'stop', 'turning'
    )),
    -- genauere Art, nur bei Hindernissen, Haltestellen und Wendeplätzen
    kind text,
    geom geometry not null
);

-- Bei Parkflächen ist der Abstand zur Kreuzung schon eingezeichnet. Sie werden nur
-- geteilt, wo eine Zufahrt oder Querung mitten hindurchführt. Die eigene Fortsetzung
-- hinter dem Ende des Ways ist keine kreuzende Straße.
with meeting as (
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
        or st_dwithin(jm.split_geom, other.road_geom, other.kerb_m)
),

-- Dieselbe Bordsteinlinie im anschließenden Way.
continued as (
    select
        t.kerb_line_id,
        following.way_id,
        case when t.leaves_at_start then st_startpoint(r.geom) else st_endpoint(r.geom) end
            as geom
    from kerb_through as t
    inner join kerb_line as own on t.kerb_line_id = own.id
    inner join road as r on own.way_id = r.way_id
    inner join kerb_line as following on t.next_id = following.id
),

crossed as (
    select m.*
    from meeting as m
    where
        (m.area_key is null or (m.is_service and st_intersects(m.strip_geom, m.other_geom)))
        and not exists (
            select 1 from continued as c
            where
                c.kerb_line_id = m.kerb_line_id
                and c.way_id = m.other_id
                and c.geom = m.junction_geom
        )
        and not exists (
            select 1 from carriageway_split as cs
            where
                cs.junction_id = m.junction_id
                and cs.way_id = m.way_id
                and cs.other_id = m.other_id
        )
        -- Endet die andere Straße hier, bleibt die gegenüberliegende Seite unberührt: Sie ist
        -- dort um mehr als die halbe Fahrbahn weiter entfernt.
        and not (
            m.away is not null
            and (
                m.is_passing
                or exists (
                    select 1 from continued as c
                    where c.kerb_line_id = m.kerb_line_id and c.geom = m.junction_geom
                )
            )
            and exists (
                select 1 from kerb_line as facing
                where
                    facing.way_id = m.way_id
                    and facing.side != m.side
                    and st_distance(m.away, m.kerb_geom) - st_distance(m.away, facing.geom)
                    > (m.kerb_m + abs(facing.offset_m)) / 2
            )
        )
)

insert into cutout (strip_id, reason, geom)
select
    strip_id,
    case when is_service then 'driveway' else 'junction' end,
    geom
from crossed
where st_intersects(strip_geom, geom)
union all
-- Vor der Kreuzung gilt neben einem Radweg der größere Abstand: rechts in Zeichenrichtung
-- der Straße, links entgegen. Geteilt wird, wo die andere Straße den Bordstein kreuzt.
select
    c.strip_id,
    'junction',
    ahead.geom
from crossed as c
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
    or (h.crossing_type != 'signal' and st_dwithin(h.strip_geom, h.geom, h.shift_m + 0.05));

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

create index on cutout (strip_id);
analyze cutout;
