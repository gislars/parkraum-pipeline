-- Haltestellen und ihr Punkt am Bordstein (ADR 0011). Ist die Seite nicht erkennbar,
-- bleibt kerb_line_id leer.
create table stop_place as
with located as (
    select
        i.node_id,
        i.kind,
        r.way_id,
        r.is_output,
        r.geom as road_geom,
        pl.geom as platform_geom,
        -- Neben der Straße zeigt die Haltestelle selbst die Seite, sonst ihr Bahnsteig.
        case
            when i.is_on_road or i.kind = 'tram' then st_closestpoint(pl.geom, st.geom)
            else st.geom
        end as side_geom,
        case when i.kind = 'tram' then st_closestpoint(pl.geom, st.geom) else st.geom end as geom
    from input_stop as i
    cross join param as p
    inner join road as r on i.way_id = r.way_id
    cross join lateral st_transform(i.geom, p.srid) as st (geom)
    cross join lateral st_transform(i.platform_geom, p.srid) as pl (geom)
),

directed as (
    select
        l.*,
        -- Kurzes Stück der Straße an dieser Stelle, für links und rechts.
        st_lineinterpolatepoint(l.road_geom, greatest(f.at - f.step, 0)) as before,
        st_lineinterpolatepoint(l.road_geom, least(f.at + f.step, 1)) as after
    from located as l
    cross join lateral (
        select
            st_linelocatepoint(l.road_geom, l.side_geom) as at,
            0.5 / st_length(l.road_geom) as step
    ) as f
),

sided as (
    select
        d.*,
        sign(
            (st_x(d.after) - st_x(d.before)) * (st_y(d.side_geom) - st_y(d.before))
            - (st_y(d.after) - st_y(d.before)) * (st_x(d.side_geom) - st_x(d.before))
        ) as turn
    from directed as d
)

select
    s.node_id,
    s.way_id,
    s.is_output,
    s.kind,
    s.turn,
    k.id as kerb_line_id,
    -- ohne Seite der Punkt der Haltestelle selbst
    coalesce(st_closestpoint(k.geom, s.geom), s.geom) as geom
from sided as s
cross join param as p
left join kerb_line as k
    on
        s.way_id = k.way_id
        and k.side = case s.turn when 1 then 'left' when -1 then 'right' end
        -- Bahnsteige in der Straßenmitte betreffen das Parken am Rand nicht.
        and (s.kind != 'tram' or st_dwithin(s.platform_geom, k.geom, p.platform_kerb_m));
