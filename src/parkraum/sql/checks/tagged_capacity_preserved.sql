-- Straßenseiten, deren erfasste Kapazität beim Verteilen verändert wurde.
select k.id
from kerb_line as k
inner join segment as s on k.id = s.kerb_line_id
where k.capacity_tagged is not null
group by k.id, k.capacity_tagged
having k.capacity_tagged != sum(s.capacity)
