"""docs/datenmodell.md beschreibt die Views in `api` vollständig."""

import re
from pathlib import Path

DOCUMENT = Path(__file__).parents[2] / "docs/datenmodell.md"


def test_every_column_is_described(run, osm):
    osm.way((0, 0), (100, 0), parking__both="lane")
    query = run()
    columns = {}
    for table, column in query(
        "select table_name, column_name from information_schema.columns"
        " where table_schema = 'api' and column_name not in ('id', 'geom')"
    ):
        columns.setdefault(table, set()).add(column)

    text = DOCUMENT.read_text(encoding="utf-8")
    sections = dict(re.findall(r"^## api\.(\w+)\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL))
    assert sections.keys() == columns.keys()
    for table, names in columns.items():
        assert names - set(re.findall(r"`(\w+)`", sections[table])) == set(), table
        # Tabellen mit der Überschrift „Spalte“ dürfen nur vorhandene Spalten nennen.
        listed = re.search(r"^\| Spalte .*\n\|.*\n((?:\|.*\n?)+)", sections[table], re.MULTILINE)
        if listed:
            first = "".join(row.split("|")[1] for row in listed[1].splitlines())
            assert set(re.findall(r"`(\w+)`", first)) <= names | {"id"}, table
