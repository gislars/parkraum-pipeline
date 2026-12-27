-- Eine Bordsteinlinie je Straßenseite, am Rand der Fahrbahn.
create table kerb_line as
select
    -- Dauerhaft gleich, solange der Way besteht.
    r.way_id * 2 + (s.side = 'right')::integer as id,
    r.way_id,
    s.side,
    -- In Fußgängerzonen sind fehlende Angaben keine Datenlücke (ADR 0018).
    coalesce(
        ps.status, case when r.highway = 'pedestrian' then 'not_expected' else 'unknown' end
    ) as status,
    ps.position,
    ps.orientation,
    -- Unplausibel viele Plätze zählen wie keine Angabe und stehen in api.tag_issue.
    case when ps.capacity <= p.street_max_capacity then ps.capacity end as capacity_tagged,
    ps.fee,
    ps.fee_conditional,
    ps.access,
    ps.zone,
    ps.maxstay,
    ps.restriction,
    ps.restriction_conditional,
    ps.access_conditional,
    ps.maxstay_conditional,
    ps.disabled,
    ps.management,
    ps.restrictions,
    ps.restrictions_temporary,
    ps.access_type,
    coalesce(ps.is_staggered, false) as is_staggered,
    s.offset_m,
    -- Hilfslinien an Zufahrten kommen erst mit den Parkflächen dazu (040_strip.sql).
    false as is_driveway,
    -- Beim Versetzen zerfallen Linien manchmal an Stützpunkten; wieder verbinden.
    st_linemerge(st_offsetcurve(r.geom, s.offset_m)) as geom
from road as r
cross join param as p
cross join
    lateral (values ('left', r.kerb_left_m), ('right', -r.kerb_right_m)) as s (side, offset_m)
left join osm.parking_side as ps on r.way_id = ps.way_id and s.side = ps.side
-- Auf Baustellen zählt kein Parken, auf Zufahrten nur, wenn es erfasst ist.
where not r.under_construction and (not r.is_service or ps.status is not null);

-- Sehr enge Kurven können beim Versetzen ganz verschwinden.
delete from kerb_line
where geom is null or st_isempty(geom);

alter table kerb_line add primary key (id);
create index on kerb_line (way_id);
create index on kerb_line using gist (geom);
analyze kerb_line;
