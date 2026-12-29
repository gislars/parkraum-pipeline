-- Liefert je verletzter Bedingung eine Zeile, dann wird nichts veröffentlicht.
select c.name
from (
    values
        (
            'Stellplätze der Kanten und Straßenseiten',
            (select sum(e.capacity) from edge as e)
            is distinct from (select sum(s.capacity) from edge_side as s)
        ),
        (
            'Stellplätze der Kanten und Parkstreifen',
            coalesce((select sum(e.capacity) from edge as e), 0)
            != coalesce((select sum(s.capacity) from edge_strip as s), 0)
        ),
        (
            'Stellplätze auf einem Kreuzungsstück',
            exists (
                select 1 from edge as e
                where e.is_connector and e.capacity > 0
            )
        ),
        (
            'doppelte Kennung einer Kante',
            exists (
                select 1 from edge_key as k
                group by k.key
                having count(*) > 1
            )
        ),
        (
            'doppelte Kennung eines Abschnitts',
            exists (
                select 1 from section_key as k
                group by k.key
                having count(*) > 1
            )
        ),
        (
            'Kante ohne Abschnitt',
            exists (
                select 1 from edge as e
                where not e.is_connector and e.section_id is null
            )
        )
) as c (name, is_violated)
where c.is_violated;
