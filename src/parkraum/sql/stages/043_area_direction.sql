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
where not a.is_point and straight.turned_m > p.area_straight_m;

update strip as s
set geom = t.geom
from straight_strip as t
where s.id = t.id;
