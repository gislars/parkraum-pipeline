-- Segmente, deren Kapazität nicht der Zahl ihrer Stellplätze entspricht.
select s.id
from segment as s
left join space as sp on s.id = sp.segment_id
group by s.id, s.capacity
having coalesce(s.capacity, 0) != count(sp.id)
