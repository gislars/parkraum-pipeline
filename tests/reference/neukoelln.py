"""Nord-Neukölln rechnen und als Kennzahlen zusammenfassen.

Als Programm: `python -m tests.reference.neukoelln DATEI` schreibt die Sollwerte neu.
"""

import json
import sys
from pathlib import Path

from parkraum import pipeline, regions, tools
from parkraum.config import load_parameters
from parkraum.database import Connection, connect

SOURCE = Path("data/neukoelln.osm.pbf")
EXPECTED = Path(__file__).with_suffix(".json")
BBOX = "13.41,52.47,13.46,52.495"

# Jede Abfrage liefert Name und Werte. Längen in ganzen Metern, damit kleinste
# Rundungsunterschiede neuer PostGIS-Versionen nicht stören.
FIGURES = {
    "Segmente, Meter, Stellplätze je Ausrichtung und Quelle": """
        select concat_ws(', ', 
                case when node_id is not null then 'Punkt' when area_id is null then 'Straße'
                    else 'Fläche' end,
                coalesce(orientation, 'ohne'), coalesce(capacity_source, 'ohne')),
            count(*), round(sum(length_m))::integer, coalesce(sum(capacity), 0)
        from core.segment group by 1 order by 1""",
    "Bordsteine, Meter je Status": """
        select status, count(*), round(sum(length_m))::integer
        from core.kerb_line group by 1 order by 1""",
    "Ausstanzungen je Grund": """
        select reason, count(*) from core.cutout group by 1 order by 1""",
    "Auffällige Tags je Code": """
        select code, count(*) from core.tag_issue group by 1 order by 1""",
    "Stellplätze je Bewirtschaftung": """
        select management, sum(capacity) from core.segment group by 1 order by 1""",
    "Stellplätze je Zugang": """
        select access_type, sum(capacity) from core.segment group by 1 order by 1""",
    "Stellplätze je Einschränkung": """
        select kind || ', ' || name, sum(capacity) from (
            select 'dauerhaft' as kind, unnest(restrictions) as name, capacity from core.segment
            union all
            select 'zeitweise', unnest(restrictions_temporary), capacity from core.segment
        ) as r group by 1 order by 1""",
    "Abseits der Straße, Objekte und Stellplätze je Art und Quelle": """
        select concat_ws(', ', kind, coalesce(capacity_source, 'ohne')), count(*),
            coalesce(sum(capacity), 0)
        from core.parking_lot group by 1 order by 1""",
    "Einfahrten je Art": """
        select coalesce(kind, 'ohne'), count(*)
        from core.parking_entrance group by 1 order by 1""",
    "Summe": """
        select 'Segmente, Meter, Stellplätze', count(*), round(sum(length_m))::integer,
            sum(capacity) from core.segment""",
}


def load(conn: Connection) -> None:
    """Importiert den Ausschnitt in eine leere Testdatenbank."""
    conn.execute("drop schema if exists osm, core, api, legacy, processing, meta cascade")
    tools.import_osm(conn, SOURCE)
    regions.add_bbox(conn, "neukoelln", BBOX)


def calculate(conn: Connection) -> pipeline.Result:
    """Rechnet alles neu; gescheiterte Kacheln sind ein Fehler."""
    result = pipeline.process(conn, load_parameters(), everything=True)
    if result.failures:
        raise RuntimeError("\n".join(result.failures.values()))
    return result


def figures(conn: Connection) -> dict[str, dict[str, list[int]]]:
    """Fasst das Ergebnis in Kennzahlen zusammen."""
    return {
        title: {str(name): [int(v) for v in values] for name, *values in conn.execute(sql)}
        for title, sql in FIGURES.items()
    }


def as_text(found: dict[str, dict[str, list[int]]]) -> str:
    """Eine Zeile je Kennzahl, damit Unterschiede im Commit gut lesbar sind."""
    blocks = [
        f"  {json.dumps(title, ensure_ascii=False)}: {{\n"
        + ",\n".join(
            f"    {json.dumps(name, ensure_ascii=False)}: {json.dumps(values)}"
            for name, values in rows.items()
        )
        + "\n  }"
        for title, rows in found.items()
    ]
    return "{\n" + ",\n".join(blocks) + "\n}\n"


if __name__ == "__main__":
    with connect() as connection:
        load(connection)
        calculate(connection)
        Path(sys.argv[1]).write_text(as_text(figures(connection)), encoding="utf-8")
