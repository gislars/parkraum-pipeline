-- Rohdaten für die Kacheln in `cell`: die Objekte, die berechnet werden, und ihr
-- Umfeld, soweit es das Ergebnis beeinflusst.
create table input_road as
select
    r.way_id,
    c.x as cell_x,
    c.y as cell_y,
    true as is_output,
    -- Auch fortgesetzte Streifen werden vollständig berechnet, aber nicht veröffentlicht.
    true as is_computed,
    r.geom
from cell as c
inner join osm.road as r
    on
        r.geom && st_tileenvelope(15, c.x, c.y)
        and meta.cell_x(r.geom) = c.x
        and meta.cell_y(r.geom) = c.y;

-- Parkplätze und Garagen abseits der Straße und alle, die sie überdecken.
create table input_lot as
select
    l.osm_type,
    l.osm_id,
    c.x as cell_x,
    c.y as cell_y,
    true as is_output,
    case l.kind
        when 'space'
            then exists (
                select 1 from osm.parking_area as a
                where
                    a.osm_type != 'N' and not a.is_space
                    and st_intersects(a.geom, st_pointonsurface(l.geom))
            )
        -- Das Dach steht über denselben Stellplätzen. Private Parkflächen zählen selbst nicht.
        when 'carport'
            then exists (
                select 1 from osm.parking_area as a
                where
                    a.osm_type != 'N'
                    and a.access is distinct from 'private' and not a.is_taxi_rank
                    and st_intersects(a.geom, l.geom)
                    and st_area(st_intersection(a.geom, l.geom))
                    >= p.lot_overlap_share * st_area(l.geom)
            )
        else false
    end as is_in_street_area,
    l.geom
from cell as c
cross join param as p
inner join osm.parking_lot as l
    on
        l.geom && st_tileenvelope(15, c.x, c.y)
        and meta.cell_x(l.geom) = c.x
        and meta.cell_y(l.geom) = c.y;

insert into input_lot (osm_type, osm_id, cell_x, cell_y, is_output, is_in_street_area, geom)
select distinct on (l.osm_type, l.osm_id)
    l.osm_type,
    l.osm_id,
    meta.cell_x(l.geom) as cell_x,
    meta.cell_y(l.geom) as cell_y,
    false as is_output,
    false as is_in_street_area,
    l.geom
from input_lot as i
inner join osm.parking_lot as l on st_intersects(l.geom, i.geom)
where
    not exists (
        select 1 from input_lot as known
        where known.osm_type = l.osm_type and known.osm_id = l.osm_id
    )
order by l.osm_type, l.osm_id;

create table input_entrance as
select
    e.node_id,
    c.x as cell_x,
    c.y as cell_y
from cell as c
inner join osm.parking_entrance as e
    on
        e.geom && st_tileenvelope(15, c.x, c.y)
        and meta.cell_x(e.geom) = c.x
        and meta.cell_y(e.geom) = c.y;

-- Straßen, deren Parkstreifen auf einem Parkplatz liegen können. Sie verringern dessen
-- geschätzte Kapazität.
create table input_lot_road as
select
    i.osm_type,
    i.osm_id,
    r.way_id
from input_lot as i
cross join param as p
inner join osm.road as r
    on st_dwithin(r.geom, i.geom, meta.web_meters(p.lot_road_m, i.geom))
where
    i.is_output
    and st_dimension(i.geom) = 2
    and exists (
        select 1 from osm.parking_lot as l
        where
            l.osm_type = i.osm_type and l.osm_id = i.osm_id
            and l.kind = 'surface' and l.capacity is null
    )
    and exists (
        select 1 from osm.parking_side as ps
        where ps.way_id = r.way_id and ps.status = 'parking'
    );

insert into input_road (way_id, cell_x, cell_y, is_output, is_computed, geom)
select distinct on (r.way_id)
    r.way_id,
    meta.cell_x(r.geom) as cell_x,
    meta.cell_y(r.geom) as cell_y,
    false as is_output,
    true as is_computed,
    r.geom
from input_lot_road as i
inner join osm.road as r on i.way_id = r.way_id
where
    not exists (
        select 1 from input_road as known
        where known.way_id = r.way_id
    )
order by r.way_id;

insert into input_road (way_id, cell_x, cell_y, is_output, is_computed, geom)
select
    r.way_id,
    meta.cell_x(r.geom) as cell_x,
    meta.cell_y(r.geom) as cell_y,
    false as is_output,
    true as is_computed,
    r.geom
from param as p
cross join
    meta.strip_chain(
        (select array_agg(i.way_id) from input_road as i),
        p.street_max_capacity,
        p.straight_min_cosine
    ) as c
inner join osm.road as r on c.way_id = r.way_id
where
    not exists (
        select 1 from input_road as known
        where known.way_id = r.way_id
    )
order by r.way_id;

create index on input_road using gist (geom);
analyze input_road;

create table input_area as
select
    meta.object_key(a.osm_type, a.osm_id) as area_key,
    a.osm_type,
    a.osm_id,
    c.x as cell_x,
    c.y as cell_y,
    true as is_output,
    a.geom
from cell as c
inner join osm.parking_area as a
    on
        a.geom && st_tileenvelope(15, c.x, c.y)
        and meta.cell_x(a.geom) = c.x
        and meta.cell_y(a.geom) = c.y;

create index on input_area using gist (geom);
analyze input_area;

-- Wendeplätze und nicht ausgewertete Wege neben Parkflächen, nur für die Hinweise.
create table input_area_turning as
select distinct a.area_key
from input_area as a
cross join param as p
inner join osm.turning_place as t
    on
        -- Den Index nutzt nur ein Umkreis, der nicht vom Wendeplatz selbst abhängt.
        t.geom && st_expand(
            a.geom,
            meta.web_meters(
                greatest(p.turning_loop_radius_m, p.turning_circle_radius_m), a.geom
            )
        )
        and st_dwithin(
            t.geom,
            a.geom,
            meta.web_meters(
                case t.kind
                    when 'turning_loop' then p.turning_loop_radius_m
                    else p.turning_circle_radius_m
                end,
                a.geom
            )
        );

create table input_area_unrated as
select distinct a.area_key
from input_area as a
cross join param as p
inner join osm.unrated_way as w
    on st_dwithin(w.geom, a.geom, meta.web_meters(p.area_reach_m, a.geom));

-- Suchgebiet je Kachel: alles, was höchstens `context_m` entfernt sein kann. Erst darin suchen und
-- dann genau prüfen, denn von jeder Straße aus gesucht fände sich jedes Objekt dutzendfach.
-- Der Abstand gilt am Ort der Straße. Den Index nutzt nur ein Umkreis am Ort des Objekts, deshalb
-- dort zuerst mit einem Zehntel Zugabe: Auf so kurzer Strecke ändert sich der Maßstab kaum.
create table input_surrounding as
select
    st_expand(
        st_setsrid(st_extent(i.geom), 3857), max(meta.web_meters(p.context_m, i.geom))
    ) as geom
from (
    select
        cell_x,
        cell_y,
        geom
    from input_road
    union all
    select
        cell_x,
        cell_y,
        geom
    from input_area
) as i
cross join param as p
group by i.cell_x, i.cell_y;

analyze input_surrounding;

-- Flächen an den Straßen, denn sie unterbrechen deren Parkstreifen. Dazu Flächen neben einzelnen
-- Stellplätzen, denn dort ist derselbe Platz gemeint (ADR 0016).
insert into input_area (area_key, osm_type, osm_id, cell_x, cell_y, is_output, geom)
select distinct on (a.osm_type, a.osm_id)
    meta.object_key(a.osm_type, a.osm_id) as area_key,
    a.osm_type,
    a.osm_id,
    meta.cell_x(a.geom) as cell_x,
    meta.cell_y(a.geom) as cell_y,
    false as is_output,
    a.geom
from input_surrounding as s
cross join param as p
inner join osm.parking_area as a on s.geom && a.geom
where
    not exists (
        select 1 from input_area as known
        where known.osm_type = a.osm_type and known.osm_id = a.osm_id
    )
    and (
        exists (
            select 1 from input_road as i
            where
                i.geom && st_expand(a.geom, 1.1 * meta.web_meters(p.context_m, a.geom))
                and st_dwithin(a.geom, i.geom, meta.web_meters(p.context_m, i.geom))
        )
        or exists (
            select 1 from input_area as i
            where
                i.osm_type = 'N'
                and i.geom && st_expand(a.geom, 1.1 * meta.web_meters(p.context_m, a.geom))
                and st_dwithin(a.geom, i.geom, meta.web_meters(p.context_m, i.geom))
        )
    )
order by a.osm_type, a.osm_id;

-- Übereinanderliegende Parkflächen zählen nur einmal (ADR 0009). Welche gilt, folgt allein aus den
-- Rohdaten, damit es nicht davon abhängt, welche Kacheln gerade gerechnet werden.
create table input_area_pair as
-- `not materialized`, damit nur in der Nähe gesucht wird und nicht im ganzen Bestand
with counted as not materialized (
    select
        osm_type,
        osm_id,
        is_space,
        geom
    from osm.parking_area
    where osm_type != 'N' and access is distinct from 'private' and not is_taxi_rank
),

large as materialized (
    select distinct on (a.osm_type, a.osm_id) a.*
    from input_area as i
    inner join counted as a on st_intersects(a.geom, i.geom)
    where i.osm_type != 'N'
    order by a.osm_type, a.osm_id
)

select
    a.osm_type,
    a.osm_id,
    a.is_space,
    a.geom,
    b.osm_type as inner_type,
    b.osm_id as inner_id,
    b.is_space as inner_is_space,
    common.geom as inner_geom,
    -- Fast gleich groß: zweimal dasselbe. Sonst ist es ein Teil der größeren.
    st_area(common.geom) >= p.area_parts_share * st_area(a.geom) as is_same
from large as a
cross join param as p
inner join counted as b
    on
        st_intersects(b.geom, a.geom)
        and (st_area(b.geom), b.osm_type, b.osm_id) < (st_area(a.geom), a.osm_type, a.osm_id)
cross join lateral st_intersection(b.geom, a.geom) as common (geom)
where st_area(common.geom) >= p.area_overlap_share * st_area(b.geom);

-- Flächen, die einzeln in ihren Teilen erfasst sind. Dann zählen die Teile.
create table input_area_divided as
select
    i.osm_type,
    i.osm_id
from input_area_pair as i
cross join param as p
where not i.is_same
group by i.osm_type, i.osm_id, i.geom, p.area_parts_share
having st_area(st_union(i.inner_geom)) >= p.area_parts_share * st_area(i.geom);

create table input_area_double as
select
    osm_type,
    osm_id
from input_area_divided
union
-- Von zwei gleichen gilt die jüngere, also die mit der höheren Nummer.
select
    older.osm_type,
    older.osm_id
from input_area_pair as i
cross join
    lateral (
        select
            t.osm_type,
            t.osm_id
        from (
            values (i.osm_type, i.osm_id, i.is_space), (i.inner_type, i.inner_id, i.inner_is_space)
        ) as t (osm_type, osm_id, is_space)
        order by t.is_space desc, t.osm_type, t.osm_id
        limit 1
    ) as older
where i.is_same
union
-- Decken die Teile zu wenig ab, zählt die ganze Fläche.
select
    i.inner_type,
    i.inner_id
from input_area_pair as i
where
    not i.is_same
    and not exists (
        select 1 from input_area_divided as d
        where d.osm_type = i.osm_type and d.osm_id = i.osm_id
    );

-- Einzelne Stellplätze in einer Parkfläche oder auf einem Parkplatz sind dort mitgezählt, außer die
-- Fläche ist ganz in Stellplätze aufgeteilt.
delete from input_area as i
using osm.parking_area as a
where
    a.osm_type = i.osm_type and a.osm_id = i.osm_id
    and (a.osm_type = 'N' or a.is_space)
    and (
        exists (
            select 1 from osm.parking_area as around
            where
                around.osm_type != 'N' and not around.is_space
                and st_intersects(around.geom, st_pointonsurface(a.geom))
                and (
                    a.osm_type = 'N'
                    or not exists (
                        select 1 from input_area_divided as d
                        where d.osm_type = around.osm_type and d.osm_id = around.osm_id
                    )
                )
        )
        or exists (
            select 1 from osm.parking_lot as around
            where
                around.osm_type != 'N'
                and around.kind not in ('space', 'garage', 'carport')
                and st_intersects(around.geom, st_pointonsurface(a.geom))
        )
    );

-- Eingezeichnete Flächen auf einem Parkplatz zählt schon dessen Kapazität mit.
create table input_area_on_lot as
select i.area_key
from input_area as i
inner join osm.parking_area as a on i.osm_type = a.osm_type and i.osm_id = a.osm_id
where
    exists (
        select 1 from osm.parking_lot as around
        where
            around.osm_type != 'N'
            and around.kind in ('surface', 'rooftop')
            and st_intersects(around.geom, st_pointonsurface(a.geom))
    );

-- Hindernisse an den berechneten Straßen und Flächen.
create table input_obstacle as
select distinct on (o.osm_type, o.osm_id)
    o.osm_type,
    o.osm_id,
    o.kind,
    o.is_marked,
    o.capacity,
    o.geom
from input_surrounding as s
cross join param as p
inner join osm.obstacle as o on s.geom && o.geom
where
    exists (
        select 1 from input_road as i
        where
            i.geom && st_expand(o.geom, 1.1 * meta.web_meters(p.context_m, o.geom))
            and st_dwithin(o.geom, i.geom, meta.web_meters(p.context_m, i.geom))
    )
    or exists (
        select 1 from input_area as i
        where
            i.is_output
            and i.geom && st_expand(o.geom, 1.1 * meta.web_meters(p.context_m, o.geom))
            and st_dwithin(o.geom, i.geom, meta.web_meters(p.context_m, i.geom))
    )
order by o.osm_type, o.osm_id;

-- Carsharing-Stationen an diesen Straßen, zu denen kein Stellplatz erfasst ist.
create table input_car_sharing as
with station as (
    select distinct on (s.osm_type, s.osm_id)
        s.osm_type,
        s.osm_id,
        s.geom,
        meta.web_meters(p.car_sharing_reach_m, s.geom) as reach
    from input_road as i
    cross join param as p
    inner join osm.car_sharing as s
        on st_dwithin(s.geom, i.geom, meta.web_meters(p.context_m, i.geom))
    where i.is_output
    order by s.osm_type, s.osm_id
)

select
    s.osm_type,
    s.osm_id,
    s.geom
from station as s
where
    not exists (
        select 1 from osm.parking_area as a
        where
            st_dwithin(a.geom, s.geom, s.reach)
            and 'car_sharing' = any(a.restrictions || a.restrictions_temporary)
    )
    and not exists (
        -- Auf einem Parkplatz abseits der Straße gehört die Station dorthin.
        select 1 from osm.parking_lot as l
        where
            st_dwithin(l.geom, s.geom, s.reach)
            and (
                'car_sharing' = any(l.restrictions || l.restrictions_temporary)
                or st_intersects(l.geom, s.geom)
            )
    )
    and not exists (
        select 1 from osm.road as r
        inner join osm.parking_side as ps on r.way_id = ps.way_id
        where
            st_dwithin(r.geom, s.geom, s.reach)
            and 'car_sharing' = any(ps.restrictions || ps.restrictions_temporary)
    );

-- Ladesäulen an den berechneten Straßen, zu denen kein Ladeplatz erfasst ist.
create table input_charging as
with station as (
    select distinct on (c.node_id)
        c.node_id,
        c.capacity,
        c.geom,
        meta.web_meters(p.charging_reach_m, c.geom) as reach
    from input_surrounding as s
    cross join param as p
    inner join osm.charging_station as c on s.geom && c.geom
    where
        exists (
            select 1 from input_road as i
            where
                i.geom && st_expand(c.geom, 1.1 * meta.web_meters(p.context_m, c.geom))
                and st_dwithin(c.geom, i.geom, meta.web_meters(p.context_m, i.geom))
        )
    order by c.node_id
)

select
    s.node_id,
    s.capacity,
    s.geom
from station as s
where
    not exists (
        select 1 from osm.parking_area as a
        where
            st_dwithin(a.geom, s.geom, s.reach)
            and 'charging' = any(a.restrictions || a.restrictions_temporary)
    )
    and not exists (
        -- Auf einem Parkplatz abseits der Straße gehört die Säule dorthin.
        select 1 from osm.parking_lot as l
        where
            st_dwithin(l.geom, s.geom, s.reach)
            and (
                'charging' = any(l.restrictions || l.restrictions_temporary)
                or st_intersects(l.geom, s.geom)
            )
    )
    and not exists (
        select 1 from osm.road as r
        inner join osm.parking_side as ps on r.way_id = ps.way_id
        where
            st_dwithin(r.geom, s.geom, s.reach)
            and 'charging' = any(ps.restrictions || ps.restrictions_temporary)
    );

-- Alle Straßen, an denen Flächen, Hindernisse, Stationen und Ladesäulen liegen könnten. Dazu das
-- Umfeld der Parkstreifen: Kreuzungen wirken über kurze, geteilte Ways hinweg, vom Parkstreifen bis
-- zum Knoten und von dort in die andere Straße (042_junction.sql). Die Nachbarn der Straße allein
-- genügen dafür nicht.
create table input_origin as
select geom from input_area
union all
select geom from input_obstacle
union all
select geom from input_car_sharing
union all
select geom from input_charging
union all
select i.geom from input_road as i
where
    exists (
        select 1 from osm.parking_side as ps
        where ps.way_id = i.way_id and ps.status = 'parking'
    );

create index on input_origin using gist (geom);
analyze input_origin;

insert into input_road (way_id, cell_x, cell_y, is_output, is_computed, geom)
with surrounding as (
    select
        st_expand(
            st_setsrid(st_extent(i.geom), 3857), max(meta.web_meters(p.context_m, i.geom))
        ) as geom
    from input_origin as i
    cross join param as p
    group by meta.cell_x(i.geom), meta.cell_y(i.geom)
),

candidate as materialized (
    select distinct on (r.way_id)
        r.way_id,
        r.geom
    from surrounding as s
    inner join osm.road as r on s.geom && r.geom
    where
        not exists (
            select 1 from input_road as known
            where known.way_id = r.way_id
        )
    order by r.way_id
)

select
    r.way_id,
    meta.cell_x(r.geom) as cell_x,
    meta.cell_y(r.geom) as cell_y,
    false as is_output,
    false as is_computed,
    r.geom
from candidate as r
cross join param as p
where
    exists (
        select 1 from input_origin as i
        where
            i.geom && st_expand(r.geom, 1.1 * meta.web_meters(p.context_m, r.geom))
            and st_dwithin(r.geom, i.geom, meta.web_meters(p.context_m, i.geom))
    )
order by r.way_id;

-- Straßen, die mit den bisherigen eine Kreuzung bilden. `offset 0` gibt die Reihenfolge vor: von
-- den bekannten Straßen über den Index. Sonst liest PostgreSQL hier den ganzen Bestand.
insert into input_road (way_id, cell_x, cell_y, is_output, is_computed, geom)
with neighbor as materialized (
    select n.way_id
    from input_road as i
    cross join
        lateral (
            select r.way_id from osm.road as r
            where r.geom && i.geom
            offset 0 -- noqa: AM09
        ) as n
    except
    select way_id from input_road
)

select
    r.way_id,
    meta.cell_x(r.geom) as cell_x,
    meta.cell_y(r.geom) as cell_y,
    false as is_output,
    false as is_computed,
    r.geom
from neighbor as n
cross join
    lateral (
        select
            o.way_id,
            o.geom
        from osm.road as o
        where o.way_id = n.way_id
        offset 0 -- noqa: AM09
    ) as r
where
    exists (
        select 1 from input_road as i
        where st_intersects(i.geom, r.geom)
    )
order by r.way_id;

alter table input_road add primary key (way_id);
alter table input_area add primary key (area_key);
analyze input_road;
analyze input_area;

-- Separat erfasste Flächen, die auf der Fahrbahn dieser Straßen liegen können (010_road.sql). Erst
-- hier, damit jede Straße im Umfeld dieselbe Breite hat wie in ihrer eigenen Kachel.
create table input_carriageway_area as
select
    i.way_id,
    a.osm_type,
    a.osm_id
from input_road as i
cross join param as p
inner join osm.parking_area as a
    on st_dwithin(a.geom, i.geom, meta.web_meters(p.context_m, i.geom))
inner join param_carriageway_share as c on a.position = c.position and c.share > 0
where
    exists (
        select 1 from osm.parking_side as ps
        where ps.way_id = i.way_id and ps.status = 'separate'
    );

analyze input_carriageway_area;

-- Parkplätze neben Straßen mit `separate`, nur für die Meldung fehlender Parkflächen.
create table input_separate_lot as
select
    i.way_id,
    l.geom
from input_road as i
cross join param as p
inner join osm.parking_lot as l
    on st_dwithin(l.geom, i.geom, meta.web_meters(p.context_m, i.geom))
where
    i.is_output
    and l.kind not in ('garage', 'carport')
    and exists (
        select 1 from osm.parking_side as ps
        where ps.way_id = i.way_id and ps.status = 'separate'
    );

analyze input_separate_lot (way_id);

-- Wege auf Parkplätzen, deren Stellplätze schon als Kapazität oder einzeln erfasst sind, nur für
-- die Meldung doppelt erfassten Parkens.
create table input_recorded_lot as
select
    i.way_id,
    l.kind,
    l.geom
from input_road as i
cross join param as p
inner join osm.road as r on i.way_id = r.way_id
cross join lateral st_lineinterpolatepoint(r.geom, 0.5) as middle (geom)
inner join osm.parking_lot as l
    on st_dwithin(l.geom, i.geom, meta.web_meters(p.area_reach_m, i.geom))
where
    i.is_output
    and r.highway = 'service'
    and exists (
        select 1 from osm.parking_side as ps
        where ps.way_id = i.way_id and ps.status = 'parking'
    )
    and (
        l.kind = 'surface' and l.capacity is not null and st_covers(l.geom, middle.geom)
        or l.kind = 'space' and exists (
            select 1 from osm.parking_lot as around
            where around.kind = 'surface' and st_covers(around.geom, middle.geom)
        )
    );

analyze input_recorded_lot (way_id);

-- Feldwege, Feuerwehrzufahrten und Gehwege für Kfz, die an einem Knoten auf eine Straße treffen.
-- Ohne gemeinsamen Knoten führen sie darüber oder darunter hindurch.
create table input_entry as
select distinct
    i.way_id,
    v.geom as node_geom,
    e.width_m,
    e.geom
from input_road as i
inner join osm.entry as e on st_intersects(e.geom, i.geom)
cross join lateral st_dumppoints(e.geom) as v
where
    exists (
        select 1 from st_dumppoints(i.geom) as own
        where own.geom = v.geom
    );

analyze input_entry (way_id);

-- Haltestellen mit ihrer nächsten Straße. Gesucht wird im ganzen Bestand, damit die
-- Zuordnung nicht davon abhängt, welche Kacheln gerade gerechnet werden.
create table input_stop as
with nearby as (
    select distinct
        s.node_id,
        s.kind,
        s.geom,
        -- Bahnsteige der Straßenbahn liegen zwischen Haltestelle und Straße.
        meta.web_meters(p.stop_reach_m, s.geom) as reach
    from input_road as i
    cross join param as p
    inner join osm.stop as s
        on st_dwithin(s.geom, i.geom, 2 * meta.web_meters(p.stop_reach_m, i.geom))
),

placed as (
    select
        n.*,
        pf.geom as platform_geom,
        case when n.kind = 'tram' then pf.geom else n.geom end as anchor
    from nearby as n
    left join lateral (
        select p.geom
        from osm.platform as p
        where st_dwithin(p.geom, n.geom, n.reach)
        order by st_distance(p.geom, n.geom), p.way_id
        limit 1
    ) as pf on true
)

select
    p.node_id,
    p.kind,
    p.geom,
    p.platform_geom,
    r.way_id,
    st_distance(r.geom, p.geom) <= meta.web_meters(1, p.geom) as is_on_road,
    -- Nur für den Hinweis, wenn die Seite nicht erkennbar ist.
    hint.platform_m
from placed as p
cross join param as pa
left join
    lateral (
        select st_distance(pf.geom, p.geom) / meta.web_meters(1, p.geom) as platform_m
        from osm.platform as pf
        where st_dwithin(pf.geom, p.geom, meta.web_meters(pa.stop_hint_reach_m, p.geom))
        order by st_distance(pf.geom, p.geom)
        limit 1
    ) as hint
    on true
cross join
    lateral (
        select
            o.way_id,
            o.geom
        from osm.road as o
        where st_dwithin(o.geom, p.anchor, p.reach)
        order by
        -- Zufahrten nur, wenn die Haltestelle darauf liegt oder nichts anderes nah ist.
            o.highway = 'service'
            and st_distance(o.geom, p.anchor) > meta.web_meters(1, p.anchor),
            st_distance(o.geom, p.anchor),
            o.highway = 'service',
            o.way_id
        limit 1
    ) as r
where exists (
    select 1 from input_road as i
    where i.way_id = r.way_id
);
