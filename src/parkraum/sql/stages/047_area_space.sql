-- Länge und Platzbedarf eingezeichneter Parkflächen (ADR 0040). Die Tiefe ist der Durchmesser des
-- größten Kreises, der hineinpasst, die Länge die eines Rechtecks mit dieser Tiefe.

-- Winkel schräger Stellplätze: Ihm folgen die Enden der Fläche. Der Umriss liegt dafür so, dass x
-- entlang seiner langen Seite läuft.
create table area_angle as
with turned as (
    select
        s.id as strip_id,
        h.hull,
        h.middle,
        long_side.azimuth,
        long_side.width_m,
        -- Fahrtrichtung daneben: rechts der Straßenlinie mit ihr, links gegen sie
        beside.azimuth as road_azimuth,
        case r.oneway
            when 'yes' then 1
            when '-1' then -1
            else case k.side when 'right' then 1 else -1 end
        end as heading
    from strip as s
    inner join parking_area as a on s.area_key = a.area_key
    inner join kerb_line as k on s.kerb_line_id = k.id
    inner join road as r on k.way_id = r.way_id
    cross join param as p
    cross join lateral st_orientedenvelope(a.geom_local) as envelope (geom)
    cross join
        lateral (
            select
                st_centroid(envelope.geom) as middle,
                st_simplifypreservetopology(
                    st_convexhull(a.geom_local), p.area_straight_m
                ) as hull
        ) as h
    cross join
        lateral (
            select
                st_azimuth(st_startpoint(d.geom), st_endpoint(d.geom)) as azimuth,
                st_area(envelope.geom) / st_length(d.geom) as width_m
            from st_dumpsegments(st_exteriorring(envelope.geom)) as d
            order by st_length(d.geom) desc, d.path
            limit 1
        ) as long_side
    cross join
        lateral meta.azimuth_beside(r.geom, st_centroid(a.geom_local)) as beside (azimuth)
    where s.orientation = 'diagonal' and not a.is_point
),

-- Nur gerade Kanten über den größten Teil der Tiefe zählen, je Ende gibt es höchstens eine.
slanted as (
    select
        t.strip_id,
        max(edge.angle_deg) filter (where edge.x < 0) as low_deg,
        max(edge.angle_deg) filter (where edge.x >= 0) as high_deg
    from turned as t
    cross join param as p
    cross join lateral st_dumpsegments(st_exteriorring(t.hull)) as d
    cross join
        lateral (
            select
                st_x(st_endpoint(d.geom)) - st_x(st_startpoint(d.geom)) as dx,
                st_y(st_endpoint(d.geom)) - st_y(st_startpoint(d.geom)) as dy,
                st_x(st_centroid(d.geom)) - st_x(t.middle) as mx,
                st_y(st_centroid(d.geom)) - st_y(t.middle) as my
        ) as local
    cross join
        lateral (
            select
                local.mx * sin(t.azimuth) + local.my * cos(t.azimuth) as x,
                abs(local.dy * sin(t.azimuth) - local.dx * cos(t.azimuth)) as across_m,
                degrees(
                    atan2(
                        abs(local.dy * sin(t.azimuth) - local.dx * cos(t.azimuth)),
                        abs(local.dx * sin(t.azimuth) + local.dy * cos(t.azimuth))
                    )
                ) as angle_deg
        ) as edge
    where
        edge.across_m >= p.area_angle_edge_share * t.width_m
        and edge.angle_deg between p.area_angle_min_deg and p.area_angle_max_deg
    group by t.strip_id
)

select
    t.strip_id,
    -- Es gilt das Ende, an dem man zuerst vorbeifährt, sonst das andere. Liegt die Fläche quer zur
    -- Straße, zählen beide gleich.
    case
        when
            abs(along.share) < p.area_turn_min_cosine and s.low_deg is not null
            and s.high_deg is not null
            then (s.low_deg + s.high_deg) / 2
        when along.share * t.heading > 0 then coalesce(s.low_deg, s.high_deg)
        else coalesce(s.high_deg, s.low_deg)
    end as angle_deg
from turned as t
inner join slanted as s on t.strip_id = s.strip_id
cross join param as p
cross join lateral (select cos(t.road_azimuth - t.azimuth) as share) as along;

create table area_space as
-- Einmal je Fläche, die Suche nach dem Kreis ist teuer.
with circle as materialized (
    select
        area_key,
        st_area(geom_local) as area_m2,
        2 * (st_maximuminscribedcircle(geom_local)).radius as depth_m
    from parking_area
    where not is_point and area_key in (select s.area_key from strip as s)
)

select
    s.id as strip_id,
    circle.depth_m,
    size.length_m,
    -- Quer und schräg stehen zwei Autos nie auf einer so kleinen Fläche.
    s.orientation != 'parallel'
    and circle.depth_m < p.area_single_depth_m
    and size.length_m < p.area_single_length_m as is_single,
    need.width_m / need.slant as space_m,
    -- So viel Länge je Auto kommt in Wirklichkeit vor, die engste bei steilen Stellplätzen.
    p.capacity_min_space * need.width_m / need.steepest as tightest_m,
    p.capacity_max_space * need.width_m / need.slant as widest_m,
    -- Viele Plätze nebeneinander sind quer selten alle so breit.
    case
        when s.orientation = 'perpendicular' then p.capacity_row_max_space * need.width_m
    end as widest_in_row_m
from strip as s
inner join parking_area as a on s.area_key = a.area_key
inner join circle on s.area_key = circle.area_key
inner join param_area_space as w
    on
        w.kind = case
            when a.is_for_disabled and s.orientation != 'parallel' then 'disabled'
            else s.orientation
        end
cross join param as p
left join area_angle as g on s.id = g.strip_id and w.kind = 'diagonal'
cross join lateral (select circle.area_m2 / nullif(circle.depth_m, 0) as length_m) as size
-- Schräg braucht ein Auto entlang der Straße mehr als seine Breite.
cross join
    lateral (
        select
            w.width_m,
            case
                when w.kind = 'diagonal'
                    then sin(radians(coalesce(g.angle_deg, p.area_angle_deg)))
                else 1
            end as slant,
            case
                when w.kind = 'diagonal' then sin(radians(p.area_angle_max_deg)) else 1
            end as steepest
    ) as need
where
    circle.depth_m > 0
    -- Tiefere Flächen haben mehrere Reihen, dafür gilt weiter der Streifen.
    and circle.depth_m < p.area_max_depth_m;

alter table area_space add primary key (strip_id);
analyze area_space (strip_id);

-- Als längs erfasste Parkflächen, die dafür sehr tief sind, zum Melden. Mit eigener Anzahl ändert
-- die Ausrichtung keine Stellplatzzahl. Auf dem Mittelstreifen stehen oft zwei Reihen längs
-- nebeneinander, Lastwagen und Busse sind breiter.
create table deep_area as
select
    s.area_key,
    replace(round(e.depth_m::numeric, 1)::text, '.', ',') as depth
from area_space as e
inner join strip as s on e.strip_id = s.id and s.row_no = 1
inner join parking_area as a on s.area_key = a.area_key
inner join param_area_space as w
    on w.kind = case when a.is_for_disabled then 'disabled' else 'perpendicular' end
cross join param as p
where
    a.orientation = 'parallel'
    and a.capacity is null
    and a.est_capacity is null
    and a.location is distinct from 'median'
    and not 'vehicle_restriction' = any(a.restrictions || a.restrictions_temporary)
    -- Kürzer hat quer auch nur ein Auto Platz.
    and e.length_m >= 2 * w.width_m
    and e.depth_m >= p.area_parallel_max_m
    -- Fehlt die Ausrichtung, nennt schon der Hinweis dazu die Tiefe.
    and not exists (
        select 1 from osm.tag_issue as i
        where
            i.osm_type = a.osm_type
            and i.osm_id = a.osm_id
            and i.code = 'orientation_assumed'
    );
