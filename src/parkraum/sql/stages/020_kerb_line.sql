-- Eine Bordsteinlinie je Straßenseite. Sie liegt am Fahrbahnrand, also um die
-- halbe Fahrbahnbreite versetzt, egal wo geparkt wird (ADR 0005).
create table kerb_line as
select
    row_number() over (order by r.way_id, s.side) as id,
    r.way_id,
    s.side,
    coalesce(ps.status, 'unknown') as status,
    ps.position,
    ps.orientation,
    ps.capacity as capacity_tagged,
    ps.fee,
    ps.fee_conditional,
    ps.access,
    ps.zone,
    ps.maxstay,
    ps.restriction,
    ps.restriction_conditional,
    s.direction * r.width_m / 2 as offset_m,
    -- Beim Versetzen zerfallen Linien manchmal an Stützpunkten; wieder verbinden.
    st_linemerge(st_offsetcurve(r.geom, s.direction * r.width_m / 2)) as geom
from road as r
cross join (values ('left', 1), ('right', -1)) as s (side, direction)
left join osm.parking_side as ps on r.way_id = ps.way_id and s.side = ps.side
-- Zufahrten zählen nur, wenn dort Parken erfasst ist.
where not r.is_service or ps.status is not null;

-- Sehr enge Kurven können beim Versetzen ganz verschwinden.
delete from kerb_line
where geom is null or st_isempty(geom);

alter table kerb_line add primary key (id);
create index on kerb_line (way_id);
create index on kerb_line using gist (geom);
analyze kerb_line;
