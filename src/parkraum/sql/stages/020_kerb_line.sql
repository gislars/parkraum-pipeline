-- Eine Bordsteinlinie je Straßenseite, am Rand der Fahrbahn.
create table kerb_line as
select
    -- Dauerhaft gleich, solange der Way besteht.
    r.way_id * 2 + (s.side = 'right')::integer as id,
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
    s.offset_m,
    -- Beim Versetzen zerfallen Linien manchmal an Stützpunkten; wieder verbinden.
    st_linemerge(st_offsetcurve(r.geom, s.offset_m)) as geom
from road as r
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
