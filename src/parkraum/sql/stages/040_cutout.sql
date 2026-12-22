-- Alle Flächen, in denen nicht geparkt werden kann, mit ihrem Grund.
-- Eine neue Regel ist ein weiteres INSERT in diese Tabelle.
create table cutout (
    kerb_line_id bigint not null,
    reason text not null,
    geom geometry not null
);

insert into cutout (kerb_line_id, reason, geom)
select
    k.id,
    case when other.is_service then 'driveway' else 'junction' end,
    other.geom
from junction_arm as own
inner join junction_arm as other
    on own.junction_id = other.junction_id and own.way_id != other.way_id
inner join kerb_line as k
    on own.way_id = k.way_id and st_intersects(k.geom, other.geom)
where k.status = 'parking';

-- Querungen und Ampeln: Radius um den nächsten Punkt am Bordstein.
with classified as (
    select
        c.*,
        st_transform(c.geom, p.srid) as geom_local
    from osm.crossing as c
    cross join param as p
),

hit as (
    select
        k.id,
        st_closestpoint(k.geom, c.geom_local) as geom,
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
    from classified as c
    inner join road as r on st_dwithin(r.geom, c.geom_local, 0.5)
    inner join kerb_line as k on r.way_id = k.way_id
    where k.status = 'parking'
)

insert into cutout (kerb_line_id, reason, geom)
select
    h.id,
    'crossing',
    st_buffer(h.geom, pc.radius_m)
from hit as h
inner join param_crossing as pc on h.crossing_type = pc.crossing_type;

create index on cutout (kerb_line_id);
analyze cutout;
