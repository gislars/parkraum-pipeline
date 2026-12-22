-- Ein Punkt je Stellplatz, gleichmäßig auf das Segment verteilt.
create table space as
select
    row_number() over (order by s.id, n.i) as id,
    s.id as segment_id,
    degrees(
        st_azimuth(
            st_lineinterpolatepoint(s.geom, (n.i - 0.75) / s.capacity),
            st_lineinterpolatepoint(s.geom, (n.i - 0.25) / s.capacity)
        )
    ) + coalesce(v.angle_deg, 0) as angle_deg,
    st_lineinterpolatepoint(s.geom, (n.i - 0.5) / s.capacity) as geom
from segment as s
inner join kerb_line as k on s.kerb_line_id = k.id
left join param_vehicle as v on k.orientation = v.orientation
cross join lateral generate_series(1, s.capacity) as n (i)
where s.capacity > 0;

alter table space add primary key (id);
create index on space (segment_id);
create index on space using gist (geom);
analyze space;
