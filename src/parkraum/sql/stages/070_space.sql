-- Ein Punkt je Stellplatz, gleichmäßig auf den Streifen verteilt.
create table space as
select
    s.id * 10000 + case when s.is_reversed then s.capacity + 1 - n.i else n.i end as id,
    s.id as segment_id,
    -- Richtung des Bordsteins zwischen vorderer und hinterer Hälfte des Fahrzeugs.
    degrees(
        st_azimuth(
            st_lineinterpolatepoint(s.geom, greatest(f.at - f.reach, 0)),
            st_lineinterpolatepoint(s.geom, least(f.at + f.reach, 1))
        )
    ) + coalesce(v.angle_deg, 0) as angle_deg,
    st_lineinterpolatepoint(s.geom, f.at) as geom
from segment as s
inner join strip as t on s.strip_id = t.id
left join param_vehicle as v on t.orientation = v.orientation
cross join lateral generate_series(1, s.capacity) as n (i)
cross join
    lateral (
        select least(greatest((s.first_m + (n.i - 1) * s.step_m) / s.length_m, 0), 1) as at
    ) as along
cross join
    lateral (
        select
            case when s.is_reversed then 1 - along.at else along.at end as at,
            s.step_m / s.length_m / 4 as reach
    ) as f
where s.capacity > 0;

alter table space add primary key (id);
create index on space (segment_id);
create index on space using gist (geom);
analyze space;
