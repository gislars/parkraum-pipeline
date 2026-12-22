-- Ein leerer Import darf nie veröffentlicht werden.
select 'keine Straßen' as problem
where not exists (select 1 from road)
