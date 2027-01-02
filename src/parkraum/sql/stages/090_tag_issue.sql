-- Auffällige Tags für die Datenpflege, jeder Hinweis mit einem Punkt auf der Karte.
create table tag_issue as
with object as (
    select
        'W' as osm_type,
        way_id as osm_id,
        cell_x,
        cell_y
    from input_road
    where is_output
    union all
    -- Zählt eine Parkfläche nicht mit, ändern bessere Tags nichts am Ergebnis.
    select
        a.osm_type,
        a.osm_id,
        a.cell_x,
        a.cell_y
    from parking_area as a
    where
        a.is_output
        and a.is_counted
        and exists (
            select 1 from area_anchor as n
            where n.area_key = a.area_key
        )
),

issue as (
    select
        o.cell_x,
        o.cell_y,
        i.osm_type,
        i.osm_id,
        i.side,
        i.code,
        coalesce(assumed.detail, i.detail) as detail,
        -- Lage in EPSG:3857, soweit sie sich nicht aus dem Objekt ergibt
        null::geometry as place
    from object as o
    inner join osm.tag_issue as i
        on o.osm_type = i.osm_type and o.osm_id = i.osm_id
    -- Die Annahme ist nur zum Rechnen da: Der Hinweis nennt ihren Grund, empfiehlt sie aber nicht.
    left join
        lateral (
            select
                'orientation fehlt, gerechnet wird mit ' || s.orientation || '. Die Fläche ist '
                || replace(round(s.depth_m::numeric, 1)::text, '.', ',') || ' m tief'
                || case
                    when s.side is null then ', das spricht für quer oder schräg'
                    else
                        case
                            when s.orientation = 'parallel'
                                then ', das ist viel fürs Längsparken. Am Way ist '
                            else '. Am Way ist '
                        end
                        || case s.side when 'left' then 'links ' else 'rechts ' end
                        || s.orientation || ' eingetragen'
                end as detail
            from area_assumed as s
            inner join parking_area as a on s.area_key = a.area_key
            where
                i.code = 'orientation_assumed'
                and a.osm_type = i.osm_type
                and a.osm_id = i.osm_id
        ) as assumed on true
    union all
    select
        o.cell_x,
        o.cell_y,
        o.osm_type,
        o.osm_id,
        tagged.side,
        'capacity_unusable',
        'capacity=' || tagged.capacity || ' ist unplausibel hoch, Kapazität geschätzt',
        null
    from object as o
    cross join param as p
    cross join
        lateral (
            select
                ps.side,
                ps.capacity
            from osm.parking_side as ps
            where o.osm_type = 'W' and ps.way_id = o.osm_id and ps.status = 'parking'
            union all
            select
                null,
                a.capacity
            from osm.parking_area as a
            where a.osm_type = o.osm_type and a.osm_id = o.osm_id
        ) as tagged
    where tagged.capacity > p.street_max_capacity
    union all
    -- Verglichen wird mit der ganzen Fläche oder Straßenseite, nicht mit dem Parkstreifen: Der ist
    -- auch kürzer, wenn etwas ausgestanzt ist oder nur ein Teil der Fläche am Bordstein liegt.
    select
        t.cell_x,
        t.cell_y,
        t.osm_type,
        t.osm_id,
        t.side,
        found.code,
        case found.code
            when 'capacity_beyond_length'
                then
                    'capacity=' || t.capacity || ' passt nicht auf ' || round(t.length_m)
                    || ' m Länge, ' || needed.how || ' braucht das etwa '
                    || round(needed.length_m) || ' m'
            else
                'capacity=' || t.capacity || ', berechnet wären es ' || t.capacity_estimated
                || ' (' || needed.how || ')'
        end,
        null
    from (
        select
            a.cell_x,
            a.cell_y,
            a.osm_type,
            a.osm_id,
            null as side,
            a.capacity,
            a.orientation,
            a.restrictions || a.restrictions_temporary as restrictions,
            shape.length_m,
            st_area(a.geom_local) / shape.length_m as depth_m,
            (
                select e.capacity from area_estimate as e
                where
                    e.area_key = a.area_key
                    and e.comparable_m >= shape.length_m
                    -- Nur was in OSM falsch sein muss: So eng oder weit parkt niemand (ADR 0040).
                    and (
                        e.length_m / nullif(a.capacity, 0)
                        not between e.tightest_m and e.widest_m
                        or a.capacity >= p.capacity_row_min
                        and e.length_m / a.capacity > e.widest_in_row_m
                    )
                    and e.is_deep_enough
                    and (e.is_parallel or a.capacity > 1)
            ) as capacity_estimated
        from parking_area as a
        cross join param as p
        cross join lateral (select st_perimeter(a.geom_local) / 2 as half_m) as outline
        -- Länge eines Rechtecks mit gleichem Umfang und gleicher Fläche, passt auch um Kurven.
        cross join
            lateral (
                select
                    (
                        outline.half_m
                        + sqrt(greatest(outline.half_m ^ 2 - 4 * st_area(a.geom_local), 0))
                    ) / 2 as length_m
            ) as shape
        where
            a.is_output
            and a.is_counted
            and not a.is_point
            -- Auf dem Mittelstreifen stehen oft mehrere Reihen nebeneinander.
            and a.location is distinct from 'median'
            and exists (
                select 1 from area_anchor as n
                where n.area_key = a.area_key
            )
        union all
        select
            r.cell_x,
            r.cell_y,
            'W',
            k.way_id,
            k.side,
            k.capacity_tagged,
            k.orientation,
            k.restrictions || k.restrictions_temporary,
            st_length(k.geom),
            0,
            null
        from kerb_line as k
        inner join road as r on k.way_id = r.way_id
        where r.is_output and k.status = 'parking'
    ) as t
    cross join param as p
    inner join param_vehicle as v on t.orientation = v.orientation
    inner join param_strip_width as w on t.orientation = w.orientation
    cross join
        lateral (
            select
                (t.capacity - 1) * v.spacing_m + v.footprint_m as length_m,
                case t.orientation
                    when 'parallel' then 'längs'
                    when 'diagonal' then 'schräg'
                    else 'quer'
                end || ' geparkt' as how,
                -- Längs wäre eine davon zugeparkt.
                1 + (
                    t.orientation != 'parallel' and t.depth_m >= p.double_row_depth * w.width_m
                )::integer as row_count
        ) as needed
    cross join
        lateral (
            select
                case
                    when
                        t.capacity > 1
                        and needed.length_m
                        > p.capacity_max_crowding * t.length_m * needed.row_count
                        then 'capacity_beyond_length'
                    when abs(t.capacity - t.capacity_estimated) >= p.capacity_min_difference
                        then 'capacity_differs'
                end as code
        ) as found
    where
        found.code is not null
        -- Motorräder brauchen weniger Platz.
        and not 'vehicle_restriction' = any(t.restrictions)
    union all
    select
        a.cell_x,
        a.cell_y,
        a.osm_type,
        a.osm_id,
        null,
        'area_too_shallow',
        s.detail,
        null
    from shallow_area as s
    inner join parking_area as a on s.area_key = a.area_key
    cross join param as p
    where
        -- Längs ragen Autos über eine flache Bucht hinaus. Zählen dort trotzdem Stellplätze, ändert
        -- ein genauerer Umriss nichts.
        not (
            a.orientation = 'parallel'
            and exists (
                select 1 from strip as t
                inner join segment as g on t.id = g.strip_id
                where t.area_key = a.area_key and g.capacity > 0
            )
        )
        -- Zeigt ein einzelner Stellplatz mit der langen Seite von der Straße weg, ist er tief genug.
        -- Gemessen ist dort seine kurze Seite, weil der Streifen der langen folgt.
        and not exists (
            select 1
            from strip as t
            inner join area_space as e on t.id = e.strip_id
            -- An einer Ecke zählt die Straße, der die Fläche im Ergebnis zugeordnet ist.
            left join area_street as named on t.area_key = named.area_key and t.row_no = 1
            inner join kerb_line as k on coalesce(named.kerb_line_id, t.kerb_line_id) = k.id
            inner join road as r on k.way_id = r.way_id
            cross join
                lateral (
                    select st_azimuth(st_startpoint(d.geom), st_endpoint(d.geom)) as azimuth
                    from
                        st_dumpsegments(
                            st_exteriorring(st_orientedenvelope(a.geom_local))
                        ) as d
                    order by st_length(d.geom) desc, d.path
                    limit 1
                ) as long_side
            where
                t.area_key = a.area_key
                and e.is_single
                and abs(
                    cos(
                        long_side.azimuth
                        - meta.azimuth_beside(r.geom, st_centroid(a.geom_local))
                    )
                ) < p.area_turn_min_cosine
        )
    union all
    select
        a.cell_x,
        a.cell_y,
        a.osm_type,
        a.osm_id,
        null,
        'area_too_deep',
        'orientation=parallel, die Fläche ist aber ' || d.depth || ' m tief',
        null
    from deep_area as d
    inner join parking_area as a on d.area_key = a.area_key
    union all
    -- Gezählt wird nur ein Eintrag. Welcher weg soll, lässt sich nur in OSM entscheiden. Einzelne
    -- Stellplätze (amenity=parking_space) in einer Parkfläche sind dagegen richtig erfasst.
    select
        a.cell_x,
        a.cell_y,
        a.osm_type,
        a.osm_id,
        null,
        'area_duplicated',
        case
            when inside.number = 1 then 'darin liegt eine weitere: '
            else 'darin liegen ' || inside.number || ' weitere: '
        end
        || array_to_string(inside.names[:3], ', ')
        || case when inside.number > 3 then ' und ' || inside.number - 3 || ' mehr' else '' end,
        null
    from parking_area as a
    cross join
        lateral (
            select
                count(*) as number,
                array_agg(
                    case i.inner_type when 'W' then 'Way ' else 'Relation ' end || i.inner_id
                    order by i.inner_type desc, i.inner_id
                ) as names
            from input_area_pair as i
            where i.osm_type = a.osm_type and i.osm_id = a.osm_id and not i.inner_is_space
        ) as inside
    where
        a.is_output
        and inside.number > 0
        and exists (
            select 1 from area_anchor as n
            where n.area_key = a.area_key
        )
    union all
    select
        a.cell_x,
        a.cell_y,
        a.osm_type,
        a.osm_id,
        null,
        'area_without_road',
        'keine Straße in der Nähe der Parkfläche',
        null
    from parking_area as a
    cross join param as p
    where
        a.is_output
        and a.is_counted
        and not exists (
            select 1 from area_anchor as n
            where n.area_key = a.area_key
        )
        and not exists (
            select 1 from input_area_on_lot as l
            where l.area_key = a.area_key
        )
        -- An einer Baustelle oder etwas neben einer Zufahrt ist die Fläche richtig erfasst.
        and not exists (
            select 1 from road as r
            where
                (r.is_service or r.under_construction)
                and st_dwithin(r.geom, a.geom_local, p.area_reach_m)
        )
        and not exists (
            select 1 from input_area_unrated as u
            where u.area_key = a.area_key
        )
    union all
    select
        a.cell_x,
        a.cell_y,
        a.osm_type,
        a.osm_id,
        null,
        'area_beyond_width',
        'parking=lane, aber laut width=' || trim_scale(r.width_m::numeric(6, 2))
        || ' neben der Fahrbahn von Way ' || r.way_id,
        null
    from parking_area as a
    cross join param as p
    inner join area_anchor as n on a.area_key = n.area_key and n.row_no = 1
    inner join kerb_line as k on n.kerb_line_id = k.id
    inner join road as r on k.way_id = r.way_id
    cross join
        lateral (
            select
                st_union(st_buffer(along.geom, abs(beside.offset_m))) as geom,
                st_union(st_buffer(along.geom, along.width_m / 2)) as centred
            from kerb_line as beside
            inner join road as along on beside.way_id = along.way_id
            where
                beside.id = k.id
                or beside.id in (
                    select ak.kerb_line_id from area_kerb as ak
                    where ak.area_key = a.area_key
                )
        ) as carriageway
    -- Richtung der Fläche ist ihre längere Seite, die der Straße gilt neben ihrer Mitte.
    cross join lateral st_centroid(a.geom_local) as center (geom)
    cross join
        lateral (
            select st_azimuth(st_startpoint(d.geom), st_endpoint(d.geom)) as azimuth
            from st_dumpsegments(st_exteriorring(st_orientedenvelope(a.geom_local))) as d
            order by st_length(d.geom) desc, d.path
            limit 1
        ) as area
    cross join lateral meta.azimuth_beside(r.geom, center.geom) as beside_road (azimuth)
    where
        a.is_output
        and a.is_counted
        and not a.is_point
        and a.position = 'lane'
        and r.is_width_tagged
        -- `width` gilt nur für die Fahrbahn entlang der Straße: nicht am Wendeplatz, nicht an der
        -- Ecke einer Kreuzung und nicht, wenn ein anderer Weg näher daneben verläuft.
        and not exists (
            select 1 from input_area_turning as t
            where t.area_key = a.area_key
        )
        and greatest(
            abs(cos(area.azimuth - beside_road.azimuth)),
            abs(sin(area.azimuth - beside_road.azimuth))
        ) >= p.area_turn_min_cosine
        and not exists (
            select 1 from road as o
            where
                o.way_id != r.way_id
                and st_dwithin(o.geom, center.geom, p.area_reach_m)
                and st_distance(o.geom, center.geom) < st_distance(r.geom, center.geom) - 0.01
                and abs(cos(area.azimuth - meta.azimuth_beside(o.geom, center.geom)))
                >= p.area_turn_min_cosine
        )
        -- Ragt sie nur teilweise hinaus, ist oft bloß die Linie der Straße ungenau.
        and st_area(st_difference(a.geom_local, carriageway.geom))
        >= p.area_beyond_share * st_area(a.geom_local)
        -- Die Bordsteine gehen vom Way in der Mitte der Fahrgasse aus. Oft liegt er stattdessen
        -- mitten auf der Fahrbahn, dann ist die Fläche richtig erfasst.
        and st_area(st_intersection(a.geom_local, carriageway.centred))
        < p.area_centred_share * st_area(a.geom_local)
    union all
    select
        a.cell_x,
        a.cell_y,
        a.osm_type,
        a.osm_id,
        null,
        'street_name_mismatch',
        'laut street:name gehört die Fläche zu „' || a.street_name || '“, daneben liegt aber „'
        || r.name || '“',
        null
    from parking_area as a
    inner join area_anchor as n on a.area_key = n.area_key and n.row_no = 1
    left join area_street as other on a.area_key = other.area_key
    inner join kerb_line as k on coalesce(other.kerb_line_id, n.kerb_line_id) = k.id
    -- Eine Zufahrt ohne Namen passt zu jeder Adresse.
    inner join road as r on k.way_id = r.way_id and r.name is not null
    where
        a.is_output
        and a.is_counted
        and r.name != a.street_name
    union all
    select
        r.cell_x,
        r.cell_y,
        'N',
        s.node_id,
        null,
        'stop_without_side',
        'Haltestelle auf der Straßenlinie, '
        || coalesce(
            'der nächste Bahnsteig ist ' || round(st.platform_m) || ' m entfernt',
            'kein Bahnsteig in der Nähe'
        ),
        st.geom
    from stop_place as s
    cross join param as p
    inner join road as r on s.way_id = r.way_id
    inner join input_stop as st on s.node_id = st.node_id and s.way_id = st.way_id
    where
        s.is_output
        and s.kind != 'tram'
        and coalesce(s.turn, 0) = 0
        -- Nur wo die Haltestelle einen Parkstreifen kürzen würde, ändert ihre Seite das Ergebnis.
        and exists (
            select 1
            from kerb_line as k
            cross join lateral st_closestpoint(k.geom, s.geom) as at_kerb (geom)
            inner join strip as t
                on
                    st_dwithin(t.geom, at_kerb.geom, p.stop_clearance_m)
                    and t.area_key is null
                    and t.position is distinct from 'street_side'
                    and (
                        k.id = t.kerb_line_id
                        or exists (
                            select 1 from kerb_link as l
                            where l.kerb_line_id = t.kerb_line_id and l.next_id = k.id
                        )
                    )
            where k.way_id = s.way_id
        )
    union all
    select
        r.cell_x,
        r.cell_y,
        'W',
        r.way_id,
        null,
        found.code,
        case found.code
            when 'lane_too_narrow'
                then
                    'laut width=' || trim_scale(r.width_m::numeric(6, 2)) || ' bleiben '
                    || case
                        when parked.is_parallel
                            then 'zwischen den längs geparkten Autos beider Seiten nur '
                        else 'beim Parken ' || parked.sides || ' nur etwa '
                    end
                    || replace((r.width_m - r.strips_m)::numeric(4, 1)::text, '.', ',') || ' m frei'
            else
                'laut width=' || trim_scale(r.width_m::numeric(6, 2))
                || ' ist die Fahrbahn zu schmal für das Parken ' || parked.sides
                || ', das braucht etwa '
                || replace(trim_scale(r.strips_m::numeric(6, 1))::text, '.', ',') || ' m'
        end,
        null
    from road as r
    cross join param as p
    cross join
        lateral (
            select
                count(*) as side_count,
                bool_and(coalesce(k.orientation = 'parallel', false)) as is_parallel,
                string_agg(
                    case k.side when 'left' then 'links' else 'rechts' end
                    || case k.orientation
                        when 'parallel' then ' längs'
                        when 'diagonal' then ' schräg'
                        when 'perpendicular' then ' quer'
                        else ''
                    end,
                    ' und ' order by k.side
                ) as sides
            from kerb_line as k
            where k.way_id = r.way_id and k.status = 'parking' and not k.is_staggered
        ) as parked
    cross join
        lateral (
            select
                case
                    when r.strips_m > r.width_m then 'parking_beyond_width'
                    when not parked.is_parallel and r.strips_m = r.width_m
                        then 'parking_beyond_width'
                    when r.width_m - r.strips_m < p.min_lane_m then 'lane_too_narrow'
                end as code
        ) as found
    where
        r.is_output
        and r.is_width_tagged
        and r.strips_m > 0
        and parked.side_count = 2
        and found.code is not null
    union all
    select
        r.cell_x,
        r.cell_y,
        s.osm_type,
        s.osm_id,
        null,
        'car_sharing_without_space',
        'Carsharing-Station am Parkstreifen, kein Carsharing-Platz in der Nähe erfasst',
        s.geom
    from input_car_sharing as s
    cross join param as p
    cross join lateral st_transform(s.geom, p.srid) as local (geom)
    cross join
        lateral (
            select k.way_id
            from kerb_line as k
            where k.status = 'parking' and st_dwithin(k.geom, local.geom, p.point_reach_m)
            order by st_distance(k.geom, local.geom), k.id
            limit 1
        ) as near
    inner join road as r on near.way_id = r.way_id
    where r.is_output
    union all
    select
        r.cell_x,
        r.cell_y,
        'W',
        k.way_id,
        k.side,
        'separate_without_area',
        case
            when facing.has_area
                then
                    'parking=separate steht für beide Seiten, eine Parkfläche ist aber nur '
                    || case k.side when 'left' then 'rechts' else 'links' end || ' erfasst'
            else
                'für die ' || case k.side when 'left' then 'linke' else 'rechte' end
                || ' Seite steht parking=separate, dort ist aber keine Parkfläche erfasst'
        end,
        null
    from kerb_line as k
    inner join road as r on k.way_id = r.way_id
    cross join param as p
    cross join
        lateral (
            -- Nur eine Fläche neben diesem Way, nicht eine im Umkreis am nächsten Way.
            select count(*) > 0 as has_area
            from kerb_line as o
            inner join area_kerb as ak on o.id = ak.kerb_line_id
            where
                o.way_id = k.way_id
                and o.side != k.side
                and o.status = 'separate'
                and st_length(ak.geom) >= p.min_segment_m
        ) as facing
    where
        r.is_output
        and k.status = 'separate'
        -- An einem kurzen Stück, etwa zwischen zwei Teilen einer Kreuzung, ist oft gar kein Platz.
        and st_length(k.geom) >= p.separate_min_m
        -- Neben einem Parkplatz sind wohl dessen Stellplätze gemeint. An einer Straße gilt das nur
        -- für die Seite, an der er liegt, an seiner Zufahrt für beide.
        and not exists (
            select 1 from input_separate_lot as l
            cross join lateral (select st_transform(l.geom, p.srid) as geom) as lot
            where
                l.way_id = k.way_id
                and st_dwithin(lot.geom, k.geom, p.area_reach_m)
                and (
                    r.is_service
                    or not exists (
                        select 1 from kerb_line as o
                        where
                            o.way_id = k.way_id
                            and o.side != k.side
                            and st_distance(o.geom, lot.geom) < st_distance(k.geom, lot.geom)
                    )
                )
        )
        and not exists (
            select 1 from separate_area as a
            where a.kerb_line_id = k.id
        )
        -- Ein kurzes Stück einer geteilten Straße hat oft keine eigene Fläche.
        and not exists (
            select 1 from kerb_link as l
            inner join separate_area as a on l.next_id = a.kerb_line_id
            where l.kerb_line_id = k.id and st_dwithin(a.geom, k.geom, p.separate_gap_m)
        )
    union all
    select
        r.cell_x,
        r.cell_y,
        'W',
        k.way_id,
        k.side,
        'parking_on_lot',
        case
            when recorded.has_capacity
                then 'Parken am Weg, aber der Parkplatz hat schon eine Kapazität'
            else 'Parken am Weg, aber die Stellplätze sind schon einzeln erfasst'
        end,
        null
    from kerb_line as k
    inner join road as r on k.way_id = r.way_id
    inner join kerb_line as facing on k.way_id = facing.way_id and k.side != facing.side
    cross join param as p
    cross join
        lateral (
            select
                bool_or(l.kind = 'surface') as has_capacity,
                st_union(
                    st_buffer(local.geom, p.lot_side_reach_m)
                ) filter (where l.kind = 'space') as spaces
            from input_recorded_lot as l
            cross join lateral st_transform(l.geom, p.srid) as local (geom)
            where
                l.way_id = k.way_id
                and (
                    l.kind = 'surface'
                    -- Einzelne Stellplätze gelten für die Seite, an der sie liegen.
                    or st_dwithin(local.geom, k.geom, p.area_reach_m)
                    and st_distance(local.geom, k.geom) < st_distance(local.geom, facing.geom)
                )
        ) as recorded
    where
        r.is_output
        and k.status = 'parking'
        and (
            recorded.has_capacity
            or st_length(st_intersection(k.geom, recorded.spaces))
            >= p.lot_side_share * st_length(k.geom)
        )
)

select
    i.cell_x,
    i.cell_y,
    i.osm_type,
    i.osm_id,
    i.side,
    i.code,
    i.detail,
    st_transform(
        coalesce(
            st_pointonsurface(i.place),
            -- Mitte der Straße, bei einer Straßenseite der nächste Punkt am Bordstein
            st_closestpoint(st_transform(k.geom, 3857), middle.geom),
            middle.geom,
            st_pointonsurface(a.geom)
        ),
        4326
    ) as geom
from issue as i
left join input_road as r on i.osm_type = 'W' and i.osm_id = r.way_id
left join kerb_line as k on r.way_id = k.way_id and i.side = k.side
left join input_area as a on i.osm_type = a.osm_type and i.osm_id = a.osm_id
cross join lateral st_lineinterpolatepoint(r.geom, 0.5) as middle (geom);
