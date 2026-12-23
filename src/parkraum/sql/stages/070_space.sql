-- Ein Punkt je Stellplatz, gleichmäßig auf das Segment verteilt.
create table space as
select
    s.id * 10000 + n.i as id,
    s.id as segment_id,
    degrees(
        st_azimuth(
            st_lineinterpolatepoint(s.geom, (n.i - 0.75) / s.capacity),
            st_lineinterpolatepoint(s.geom, (n.i - 0.25) / s.capacity)
        )
    ) + coalesce(v.angle_deg, 0) as angle_deg,
    st_lineinterpolatepoint(s.geom, (n.i - 0.5) / s.capacity) as geom
from segment as s
inner join strip as t on s.strip_id = t.id
left join param_vehicle as v on t.orientation = v.orientation
cross join lateral generate_series(1, s.capacity) as n (i)
where s.capacity > 0;

alter table space add primary key (id);
create index on space (segment_id);
create index on space using gist (geom);
analyze space;
