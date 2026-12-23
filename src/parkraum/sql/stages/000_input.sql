-- Rohdaten für die Kacheln in `cell`: die Objekte, die berechnet werden, und ihr
-- Umfeld, soweit es das Ergebnis beeinflusst.
create table input_road as
select
    r.way_id,
    c.x as cell_x,
    c.y as cell_y,
    true as is_output,
    r.geom
from cell as c
inner join osm.road as r
    on
        r.geom && st_tileenvelope(15, c.x, c.y)
        and meta.cell_x(r.geom) = c.x
        and meta.cell_y(r.geom) = c.y;

create index on input_road using gist (geom);
analyze input_road;

create table input_area as
select
    a.area_id,
    c.x as cell_x,
    c.y as cell_y,
    true as is_output,
    a.geom
from cell as c
inner join osm.parking_area as a
    on
        a.geom && st_tileenvelope(15, c.x, c.y)
        and meta.cell_x(a.geom) = c.x
        and meta.cell_y(a.geom) = c.y;

-- Flächen an den Straßen, denn sie unterbrechen deren Parkstreifen.
insert into input_area
select distinct on (a.area_id)
    a.area_id,
    meta.cell_x(a.geom) as cell_x,
    meta.cell_y(a.geom) as cell_y,
    false as is_output,
    a.geom
from input_road as r
cross join param as p
inner join osm.parking_area as a
    on st_dwithin(a.geom, r.geom, meta.web_meters(p.context_m, r.geom))
where
    not exists (
        select 1 from input_area as known
        where known.area_id = a.area_id
    )
order by a.area_id;

-- Straßen an den Flächen.
insert into input_road
select distinct on (r.way_id)
    r.way_id,
    meta.cell_x(r.geom) as cell_x,
    meta.cell_y(r.geom) as cell_y,
    false as is_output,
    r.geom
from input_area as a
cross join param as p
inner join osm.road as r
    on st_dwithin(r.geom, a.geom, meta.web_meters(p.context_m, a.geom))
where
    not exists (
        select 1 from input_road as known
        where known.way_id = r.way_id
    )
order by r.way_id;

-- Straßen, die mit den bisherigen eine Kreuzung bilden.
insert into input_road
select distinct on (r.way_id)
    r.way_id,
    meta.cell_x(r.geom) as cell_x,
    meta.cell_y(r.geom) as cell_y,
    false as is_output,
    r.geom
from input_road as i
inner join osm.road as r on st_intersects(r.geom, i.geom)
where
    not exists (
        select 1 from input_road as known
        where known.way_id = r.way_id
    )
order by r.way_id;

alter table input_road add primary key (way_id);
alter table input_area add primary key (area_id);
analyze input_road;
analyze input_area;
