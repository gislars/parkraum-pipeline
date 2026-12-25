-- Streifen und Flächen, deren erfasste Kapazität beim Verteilen verändert wurde.
select min(t.id) as strip_id
from strip as t
inner join segment as s on t.id = s.strip_id
where t.capacity_tagged is not null
group by t.capacity_group, t.capacity_tagged
having t.capacity_tagged != sum(s.capacity)
