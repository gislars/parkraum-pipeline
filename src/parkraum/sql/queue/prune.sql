-- Entfernt Kacheln und Ergebnisse, die zu keiner Region mehr gehören.
create temporary table wanted as
select
    meta.cell_x(r.geom) as x,
    meta.cell_y(r.geom) as y
from meta.region_part as p
inner join osm.road as r on st_intersects(r.geom, p.geom)
union
select
    meta.cell_x(a.geom),
    meta.cell_y(a.geom)
from meta.region_part as p
inner join osm.parking_area as a on st_intersects(a.geom, p.geom)
union
select
    meta.cell_x(l.geom),
    meta.cell_y(l.geom)
from meta.region_part as p
inner join osm.parking_lot as l on st_intersects(l.geom, p.geom)
union
select
    meta.cell_x(e.geom),
    meta.cell_y(e.geom)
from meta.region_part as p
inner join osm.parking_entrance as e on st_intersects(e.geom, p.geom);

create temporary table dropped as
select
    x,
    y
from meta.cell
except
select
    x,
    y
from wanted;

delete from core.kerb_line as t using dropped as d
where t.cell_x = d.x and t.cell_y = d.y;
delete from core.segment as t using dropped as d
where t.cell_x = d.x and t.cell_y = d.y;
delete from core.space as t using dropped as d
where t.cell_x = d.x and t.cell_y = d.y;
delete from core.cutout as t using dropped as d
where t.cell_x = d.x and t.cell_y = d.y;
delete from core.parking_area as t using dropped as d
where t.cell_x = d.x and t.cell_y = d.y;
delete from core.parking_lot as t using dropped as d
where t.cell_x = d.x and t.cell_y = d.y;
delete from core.parking_entrance as t using dropped as d
where t.cell_x = d.x and t.cell_y = d.y;
delete from core.tag_issue as t using dropped as d
where t.cell_x = d.x and t.cell_y = d.y;
delete from meta.cell as t using dropped as d
where t.x = d.x and t.y = d.y;
drop table wanted, dropped;
