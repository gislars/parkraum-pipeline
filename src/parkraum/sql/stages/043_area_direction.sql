-- Liegt nur ein kleiner Teil einer geraden Parkfläche am Bordstein, weil sie quer zur Straße liegt
-- oder über deren Ende hinausreicht, folgt ihr Streifen ihrer eigenen Längskante (ADR 0036).
-- Das gilt auch, wenn er viel länger ist als sie, weil die Straße um sie herum abbiegt.
create table own_edge as
select
    s.id,
    case when facing.is_outside then edge.geom else st_reverse(edge.geom) end as geom
from strip as s
inner join parking_area as a on s.area_key = a.area_key
inner join kerb_line as k on s.kerb_line_id = k.id
inner join road as r on k.way_id = r.way_id
inner join param_strip_width as w on s.orientation = w.orientation
cross join param as p
cross join lateral st_orientedenvelope(a.geom_local) as envelope (geom)
-- Von den beiden Längskanten zählt die näher an der Straße.
cross join
    lateral (
        select
            long_side.geom,
            long_side.length_m
        from (
            select
                d.path,
                d.geom,
                st_length(d.geom) as length_m
            from st_dumpsegments(st_exteriorring(envelope.geom)) as d
            order by st_length(d.geom) desc, d.path
            limit 2
        ) as long_side
        order by st_distance(st_lineinterpolatepoint(long_side.geom, 0.5), r.geom), long_side.path
        limit 1
    ) as edge
-- Wie am Bordstein liegt die Fläche links der Linie, wenn sie links der Straße liegt.
cross join
    lateral (
        select
            (
                sin(
                    st_azimuth(st_startpoint(edge.geom), st_centroid(envelope.geom))
                    - st_azimuth(st_startpoint(edge.geom), st_endpoint(edge.geom))
                ) < 0
            ) = (k.side = 'left') as is_outside
    ) as facing
where
    not a.is_point
    -- Tiefer sind nur Parkinseln mit mehreren Reihen, um die eine Straße herumführt.
    and (
        st_area(a.geom_local) / edge.length_m <= p.area_row_max_depth * w.width_m
        or a.location = 'median' and st_length(s.geom) * p.area_straight_share > edge.length_m
    )
    and (
        st_length(s.geom) * p.area_straight_share > edge.length_m
        or (
            st_length(s.geom) < p.area_kerb_share * edge.length_m
            -- Sonst wäre die längere Seite womöglich die Tiefe eines einzelnen Stellplatzes.
            and st_area(a.geom_local) / edge.length_m >= p.area_row_min_depth * w.width_m
        )
    )
    and st_area(a.geom_local) >= p.area_straight_share * st_area(envelope.geom)
    -- Zwei Reihen teilen sich die Fläche schon.
    and not exists (
        select 1 from strip as o
        where o.area_key = s.area_key and o.id != s.id
    );

-- Was bei schrägen Flächen über die Kante an der Straße hinausragt, ist darin schon enthalten.
update strip as s
set
    geom = o.geom,
    overhang_m = 0
from own_edge as o
where s.id = o.id;

-- Knickt die OSM-Linie neben einer geraden Parkfläche ab, behält der Streifen deren Richtung.
-- Seine Mitte bleibt im selben Abstand zur Straße (ADR 0033).
create table straight_strip as
select
    l.id,
    straight.geom,
    l.geom as kerb_geom
from strip as l
inner join parking_area as a on l.area_key = a.area_key
left join area_edge as e on l.area_key = e.area_key and l.row_no = e.row_no
cross join param as p
cross join
    lateral (
        select
            st_lineinterpolatepoint(l.geom, 0.5) as middle,
            st_length(l.geom) as length_m,
            st_azimuth(st_startpoint(l.geom), st_endpoint(l.geom)) as azimuth
    ) as old
cross join
    lateral (
        select
            turn.geom,
            st_hausdorffdistance(turn.geom, l.geom) as turned_m
        from (
            select
                st_length(d.geom) as length_m,
                side.azimuth
                + case when cos(side.azimuth - old.azimuth) < 0 then pi() else 0 end as azimuth
            from
                st_dumpsegments(
                    st_exteriorring(st_simplify(a.geom_local, p.area_straight_m))
                ) as d
            cross join
                lateral (
                    select st_azimuth(st_startpoint(d.geom), st_endpoint(d.geom)) as azimuth
                ) as side
            where abs(cos(side.azimuth - old.azimuth)) >= p.area_turn_min_cosine
            order by st_length(d.geom) desc, d.path
            limit 1
        ) as edge
        -- Ausdehnung der Fläche oder ihrer Kante an der Straße, von der Mitte des Streifens aus
        cross join
            lateral (
                select
                    min(ahead.m) as from_m,
                    max(ahead.m) as to_m
                from st_dumppoints(coalesce(e.geom, a.geom_local)) as v
                cross join
                    lateral (
                        select
                            (st_x(v.geom) - st_x(old.middle)) * sin(edge.azimuth)
                            + (st_y(v.geom) - st_y(old.middle)) * cos(edge.azimuth) as m
                    ) as ahead
            ) as extent
        -- Länger als bisher wird der Streifen nicht: Dort endet die Straße.
        cross join
            lateral (
                select
                    case when is_own.fits then extent.from_m else -old.length_m / 2 end
                        as from_m,
                    case when is_own.fits then extent.to_m else old.length_m / 2 end as to_m
                from (
                    select
                        extent.to_m - extent.from_m between p.min_segment_m and old.length_m
                            as fits
                ) as is_own
            ) as kept
        cross join
            lateral (
                select
                    st_makeline(
                        st_translate(
                            old.middle,
                            sin(edge.azimuth) * kept.from_m,
                            cos(edge.azimuth) * kept.from_m
                        ),
                        st_translate(
                            old.middle,
                            sin(edge.azimuth) * kept.to_m,
                            cos(edge.azimuth) * kept.to_m
                        )
                    ) as geom
            ) as turn
        where edge.length_m >= p.area_straight_share * (extent.to_m - extent.from_m)
    ) as straight
where
    not a.is_point
    and straight.turned_m > p.area_straight_m
    and not exists (
        select 1 from own_edge as o
        where o.id = l.id
    );

update strip as s
set geom = t.geom
from straight_strip as t
where s.id = t.id;
