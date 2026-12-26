-- Entfernt Kacheln und Ergebnisse, die zu keiner Region mehr gehören.
create temporary table dropped as
select
    x,
    y
from meta.cell
except
select
    x,
    y
from meta.wanted_cell();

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
drop table dropped;
