-- Alle Flächen, in denen nicht geparkt werden kann, mit ihrem Grund.
-- Eine neue Regel ist ein weiteres INSERT in diese Tabelle.
create table cutout (
    strip_id bigint not null,
    reason text not null
    check (reason in ('crossing', 'driveway', 'junction', 'obstacle', 'parking_area', 'stop')),
    -- genauere Art, nur bei Hindernissen und Haltestellen
    kind text,
    geom geometry not null
);

-- Bei Parkflächen ist der Abstand zur Kreuzung schon eingezeichnet. Sie werden nur
-- geteilt, wo eine Zufahrt oder Querung mitten hindurchführt. Die eigene Fortsetzung
-- hinter dem Ende des Ways ist keine kreuzende Straße.
insert into cutout (strip_id, reason, geom)
select
    s.id,
    case when other.is_service then 'driveway' else 'junction' end,
    other.geom
from junction_arm as own
inner join junction as j on own.junction_id = j.id
inner join junction_arm as other
    on own.junction_id = other.junction_id and own.way_id != other.way_id
inner join road as r on other.way_id = r.way_id
inner join road as own_road on own.way_id = own_road.way_id
inner join kerb_line as k on own.way_id = k.way_id
inner join strip_kerb as sk on k.id = sk.kerb_line_id
inner join strip as s on sk.strip_id = s.id and st_intersects(s.geom, other.geom)
where
    (s.area_key is null or (other.is_service and st_intersects(s.geom, r.geom)))
    and not exists (
        select 1
        from kerb_through as t
        inner join kerb_line as following on t.next_id = following.id
        where
            t.kerb_line_id = k.id
            and following.way_id = other.way_id
            and j.geom = case
                when t.leaves_at_start then st_startpoint(own_road.geom)
                else st_endpoint(own_road.geom)
            end
    );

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

-- Haltestellen, auch wenn der Way davor oder dahinter endet. Parkbuchten sind schon so
-- eingezeichnet, wie dort geparkt werden kann.
insert into cutout (strip_id, reason, kind, geom)
select distinct
    s.id,
    'stop',
    sp.kind,
    st_buffer(sp.geom, p.stop_clearance_m)
from stop_place as sp
cross join param as p
inner join strip as s
    on
        s.area_key is null
        and s.position is distinct from 'street_side'
        and st_dwithin(s.geom, sp.geom, p.stop_clearance_m)
where
    s.kerb_line_id = sp.kerb_line_id
    or exists (
        select 1 from kerb_link as l
        where l.kerb_line_id = s.kerb_line_id and l.next_id = sp.kerb_line_id
    );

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
