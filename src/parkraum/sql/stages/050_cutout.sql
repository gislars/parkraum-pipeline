-- Alle Flächen, in denen nicht geparkt werden kann, mit ihrem Grund.
-- Eine neue Regel ist ein weiteres INSERT in diese Tabelle.
create table cutout (
    strip_id bigint not null,
    reason text not null,
    geom geometry not null
);

-- Bei Parkflächen ist der Abstand zur Kreuzung schon eingezeichnet. Sie werden nur
-- geteilt, wo eine Zufahrt oder Querung mitten hindurchführt.
insert into cutout (strip_id, reason, geom)
select
    s.id,
    case when other.is_service then 'driveway' else 'junction' end,
    other.geom
from junction_arm as own
inner join junction_arm as other
    on own.junction_id = other.junction_id and own.way_id != other.way_id
inner join road as r on other.way_id = r.way_id
inner join kerb_line as k on own.way_id = k.way_id
inner join strip_kerb as sk on k.id = sk.kerb_line_id
inner join strip as s on sk.strip_id = s.id and st_intersects(s.geom, other.geom)
where s.area_id is null or (other.is_service and st_intersects(s.geom, r.geom));

-- Wo eine Parkfläche liegt, gilt sie und nicht der Streifen der Straßenlinie.
insert into cutout (strip_id, reason, geom)
select
    s.id,
    'parking_area',
    st_buffer(ak.geom, 0.5, 'endcap=flat')
from area_kerb as ak
inner join strip as s on ak.kerb_line_id = s.kerb_line_id and s.area_id is null;

-- Querungen und Ampeln: Radius um den nächsten Punkt am Bordstein.
with hit as (
    select
        s.id,
        s.area_id,
        s.geom as strip_geom,
        st_closestpoint(k.geom, point.geom) as geom,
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
    where st_dwithin(r.geom, point.geom, 0.5)
)

insert into cutout (strip_id, reason, geom)
select
    h.id,
    'crossing',
    st_buffer(h.geom, pc.radius_m)
from hit as h
inner join param_crossing as pc on h.crossing_type = pc.crossing_type
where
    h.area_id is null
    or (h.crossing_type != 'signal' and st_dwithin(h.strip_geom, h.geom, 0.05));

create index on cutout (strip_id);
analyze cutout;
