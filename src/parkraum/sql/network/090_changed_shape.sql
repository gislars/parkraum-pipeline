-- Umrisse aller Abschnitte, die neu, geändert oder verschwunden sind, für map_tiles.sql
create table changed_shape as
select o.geom
from old_network_row as o
where
    not exists (
        select 1 from network_row as n
        where n.hash = o.hash
    )
union all
select n.geom
from network_row as n
where not exists (
    select 1 from old_network_row as o
    where o.hash = n.hash
);
