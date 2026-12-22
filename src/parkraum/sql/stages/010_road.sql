-- Straßen in metrischen Koordinaten, jede mit einer Fahrbahnbreite.
create table road as
select
    r.way_id,
    r.highway,
    r.service,
    r.name,
    r.oneway,
    r.operator_type,
    r.surface,
    r.highway = 'service' as is_service,
    r.width_m is not null as is_width_tagged,
    coalesce(r.width_m, w.width_m, d.width_m)::double precision as width_m,
    st_transform(r.geom, p.srid) as geom
from osm.road as r
cross join param as p
inner join param_road_width as d on d.road_class = 'default'
left join param_road_width as w
    on w.road_class = case when r.service = 'driveway' then 'driveway' else r.highway end;

alter table road add primary key (way_id);
create index on road using gist (geom);
analyze road;
