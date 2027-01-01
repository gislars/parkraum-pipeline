-- Knoten, an denen mindestens drei Straßenarme zusammentreffen. Zwei Arme sind
-- nur eine fortgesetzte Straße, die in OSM geteilt wurde.
create table junction as
with vertex as (
    select
        r.way_id,
        d.geom,
        case when d.path[1] in (1, st_npoints(r.geom)) then 1 else 2 end as arms
    from road as r
    cross join lateral st_dumppoints(r.geom) as d
)

select
    row_number() over () as id,
    geom,
    array_agg(distinct way_id) as way_ids
from vertex
group by geom
having sum(arms) >= 3 and count(distinct way_id) >= 2;

alter table junction add primary key (id);
create index on junction using gist (geom);
analyze junction;

-- Wo sich eine Straße in zwei Richtungsfahrbahnen teilt, treffen sich auch drei Arme. Sie sind
-- dieselbe Straße und halten sich nicht gegenseitig frei (ADR 0007).
create table carriageway_arm as
select
    j.id as junction_id,
    r.way_id,
    r.name,
    r.oneway in ('yes', '-1') as is_carriageway,
    -- Führt der Verkehr vom Knoten weg?
    e.is_start = (r.oneway = 'yes') as is_leaving,
    e.inward
from junction as j
cross join lateral unnest(j.way_ids) as a (way_id)
inner join road as r on a.way_id = r.way_id
cross join
    lateral (
        values
            (
                true,
                st_startpoint(r.geom),
                st_azimuth(st_pointn(r.geom, 1), st_pointn(r.geom, 2))
            ),
            (
                false,
                st_endpoint(r.geom),
                st_azimuth(st_pointn(r.geom, -1), st_pointn(r.geom, -2))
            )
    ) as e (is_start, geom, inward)
where e.geom = j.geom and not st_isclosed(r.geom) and not r.is_service;

create index on carriageway_arm (junction_id);
analyze carriageway_arm (junction_id, way_id, name);

create table carriageway_split as
select distinct
    whole.junction_id,
    own.way_id,
    other.way_id as other_id
from carriageway_arm as whole
cross join param as p
inner join carriageway_arm as leaving
    on
        whole.junction_id = leaving.junction_id
        and whole.name = leaving.name
        and leaving.is_carriageway
        and leaving.is_leaving
        and cos(whole.inward - leaving.inward) < -p.straight_min_cosine
inner join carriageway_arm as entering
    on
        whole.junction_id = entering.junction_id
        and whole.name = entering.name
        and entering.is_carriageway
        and not entering.is_leaving
        and cos(whole.inward - entering.inward) < -p.straight_min_cosine
cross join lateral (values (whole.way_id), (leaving.way_id), (entering.way_id)) as own (way_id)
cross join lateral (values (whole.way_id), (leaving.way_id), (entering.way_id)) as other (way_id)
where whole.is_carriageway is not true and own.way_id != other.way_id;

-- Sind beide Fahrbahnen ein einziger Way, läuft er wie ein V durch den Knoten. Dann gilt das nur
-- für die ungeteilte Straße: Der Bordstein des V führt um die Gabelung herum über ihre Fahrbahn.
insert into carriageway_split (junction_id, way_id, other_id)
select distinct
    whole.junction_id,
    whole.way_id,
    r.way_id as other_id
from carriageway_arm as whole
cross join param as p
inner join junction as j on whole.junction_id = j.id
cross join lateral unnest(j.way_ids) as a (way_id)
inner join road as r
    on
        a.way_id = r.way_id
        and whole.name = r.name
        and r.oneway in ('yes', '-1')
        and not r.is_service
cross join lateral st_dumppoints(r.geom) as v
where
    whole.is_carriageway is not true
    and whole.way_id != r.way_id
    and v.geom = j.geom
    and v.path[1] between 2 and st_npoints(r.geom) - 1
    and cos(whole.inward - st_azimuth(v.geom, st_pointn(r.geom, v.path[1] - 1)))
    < -p.straight_min_cosine
    and cos(whole.inward - st_azimuth(v.geom, st_pointn(r.geom, v.path[1] + 1)))
    < -p.straight_min_cosine;

create index on carriageway_split (junction_id, way_id);
analyze carriageway_split;

-- Nur Knoten, in deren Nähe eine Straße einen Parkstreifen hat, sonst gibt es nichts freizuhalten.
create table parking_junction as
with parking_way as (
    select distinct
        r.way_id,
        r.geom
    from strip_kerb as sk
    inner join kerb_line as k on sk.kerb_line_id = k.id
    inner join road as r on k.way_id = r.way_id
)

select distinct
    j.id,
    j.geom,
    j.way_ids
from parking_way as w
cross join param as p
inner join junction as j on st_dwithin(j.geom, w.geom, p.junction_reach_m);

analyze parking_junction (id);

-- Oft ist eine Straße in OSM kurz hinter dem Knoten geteilt. Dann gehört das nächste Stück
-- geradeaus dazu, so weit die Kreuzung wirkt.
create table junction_member as
with recursive way_end as (
    select
        r.way_id,
        r.is_service,
        e.is_start,
        e.geom,
        e.inward
    from road as r
    cross join
        lateral (
            values
                (
                    true,
                    st_startpoint(r.geom),
                    st_azimuth(st_pointn(r.geom, 1), st_pointn(r.geom, 2))
                ),
                (
                    false,
                    st_endpoint(r.geom),
                    st_azimuth(st_pointn(r.geom, -1), st_pointn(r.geom, -2))
                )
        ) as e (is_start, geom, inward)
    where not st_isclosed(r.geom)
),

way_link as (
    select distinct on (o.way_id, o.is_start)
        o.way_id,
        o.is_start as leaves_at_start,
        o.geom,
        f.way_id as next_id,
        f.is_start as enters_at_start
    from way_end as o
    cross join param as p
    inner join way_end as f
        on o.geom = f.geom and o.way_id != f.way_id and o.is_service = f.is_service
    where cos(o.inward - f.inward) < -p.straight_min_cosine
    order by o.way_id, o.is_start, cos(o.inward - f.inward), f.way_id
),

-- Vom Anfang der Straße aus wird rückwärts gezählt.
chain as (
    select
        j.id as junction_id,
        arm.way_id,
        j.geom as junction_geom,
        j.way_ids as seen,
        arm.way_id as current_id,
        d.step,
        0 as place,
        d.step = -1 as leaves_at_start,
        null::bigint as previous_id,
        null::boolean as is_previous_reversed,
        null::geometry as split_geom
    from parking_junction as j
    cross join lateral unnest(j.way_ids) as arm (way_id)
    cross join (values (1), (-1)) as d (step)
    union all
    select
        c.junction_id,
        c.way_id,
        c.junction_geom,
        c.seen || l.next_id,
        l.next_id,
        c.step,
        c.place + c.step,
        not l.enters_at_start,
        c.current_id,
        c.leaves_at_start = (c.step = 1),
        l.geom
    from chain as c
    cross join param as p
    inner join way_link as l
        on
            c.current_id = l.way_id
            and c.leaves_at_start = l.leaves_at_start
            and l.next_id != all(c.seen)
            and c.junction_geom != l.geom
            and st_dwithin(l.geom, c.junction_geom, p.junction_reach_m)
)

select
    c.junction_id,
    c.way_id,
    c.current_id as member_id,
    c.place,
    -- läuft der Straße am Knoten entgegen, links und rechts sind also vertauscht
    c.leaves_at_start = (c.step = 1) as is_reversed,
    -- das Stück davor, vom Knoten aus gesehen, und wo es endet
    c.previous_id,
    c.is_previous_reversed,
    c.split_geom
from chain as c
where c.place != 0 or c.step = 1;

create index on junction_member (junction_id, way_id);
analyze junction_member (junction_id, way_id, member_id, previous_id);

-- Ein Stück, das mehrere Straßen des Knotens erreichen, führt wie der Bogen einer Schleife zu ihm
-- zurück. Es kreuzt keine von ihnen, sonst würde es sich selbst freihalten.
create table junction_line as
select
    m.junction_id,
    m.way_id,
    st_makeline(line.geom order by m.place) as geom,
    st_makeline(line.geom order by m.place) filter (where not m.is_shared) as crossing_geom
from (
    select
        *,
        count(*) over (partition by junction_id, member_id) > 1 as is_shared
    from junction_member
) as m
inner join road as r on m.member_id = r.way_id
cross join
    lateral (
        select case when m.is_reversed then st_reverse(r.geom) else r.geom end as geom
    ) as line
group by m.junction_id, m.way_id;

create index on junction_line (junction_id);
analyze junction_line (junction_id, way_id);

-- Je Knoten und Straße die Fläche, die in den anderen Straßen frei bleiben muss.
create table junction_arm as
select
    j.id as junction_id,
    r.way_id,
    r.is_service,
    -- Endet die Straße hier, zeigt dieser Punkt, auf welcher Seite der anderen sie liegt.
    case
        when st_equals(j.geom, st_startpoint(l.geom)) and not st_isclosed(l.geom)
            then st_lineinterpolatepoint(l.geom, away.share)
        when st_equals(j.geom, st_endpoint(l.geom)) and not st_isclosed(l.geom)
            then st_lineinterpolatepoint(l.geom, 1 - away.share)
    end as away,
    l.geom as road_geom,
    greatest(r.kerb_left_m, r.kerb_right_m) as kerb_m,
    area.geom,
    -- Größerer Abstand vor der Kreuzung für Straßen mit Radweg (ADR 0028).
    area.cycle_track_geom
from parking_junction as j
cross join param as p
inner join junction_line as l on j.id = l.junction_id
inner join road as r on l.way_id = r.way_id
cross join
    lateral (
        select least(p.junction_reach_m / 2 / st_length(l.geom), 1) as share
    ) as away
-- `offset 0`, sonst verschneidet PostgreSQL für jeden der beiden Abstände neu.
cross join
    lateral (
        select st_intersection(l.crossing_geom, st_buffer(j.geom, p.junction_reach_m)) as geom
        offset 0 -- noqa: AM09, PRS
    ) as arm_line
cross join lateral (
    select
        (array_agg(f.geom) filter (where not c.is_cycle_track))[1] as geom,
        (array_agg(f.geom) filter (where c.is_cycle_track and not r.is_service))[1]
            as cycle_track_geom
    from (
        values (false, p.junction_clearance_m), (true, p.junction_clearance_cycle_track_m)
    ) as c (is_cycle_track, clearance_m)
    cross join
        lateral (
            select
                case
                    when r.is_service then greatest(r.kerb_left_m, p.min_driveway_radius_m)
                    else r.kerb_left_m + c.clearance_m
                end as left_m,
                case
                    when r.is_service then greatest(r.kerb_right_m, p.min_driveway_radius_m)
                    else r.kerb_right_m + c.clearance_m
                end as right_m
        ) as keep
    -- Die OSM-Linie liegt nicht immer mittig: erst zur Mitte versetzen, dann beidseitig
    -- puffern. Einseitige Puffer brechen in GEOS an manchen Linien ab.
    cross join lateral (
        select
            st_buffer(
                case
                    when abs(keep.left_m - keep.right_m) < 0.01 then arm_line.geom
                    else st_offsetcurve(arm_line.geom, (keep.left_m - keep.right_m) / 2)
                end,
                (keep.left_m + keep.right_m) / 2,
                'endcap=flat'
            ) as geom
    ) as f
) as area;

create index on junction_arm (junction_id);
analyze junction_arm (junction_id, way_id);
