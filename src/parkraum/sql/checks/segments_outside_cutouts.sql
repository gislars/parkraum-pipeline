-- Segmente, die in eine gesperrte Fläche hineinragen (1 cm Toleranz).
select s.id
from segment as s
inner join cutout as c on s.kerb_line_id = c.kerb_line_id and st_intersects(s.geom, c.geom)
where st_length(st_intersection(s.geom, c.geom)) > 0.01
