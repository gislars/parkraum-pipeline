"""Welche Dateien eine vollständige Neuberechnung auslösen."""

import shutil

import pytest

from parkraum import pipeline
from parkraum.config import load_parameters


@pytest.mark.parametrize(
    ("name", "is_rule"),
    [
        ("stages/060_segment.sql", True),
        ("publish.sql", True),
        ("setup.sql", True),
        # Laufen nur mit den Kennzahlen, nach der Berechnung.
        ("statistics.sql", False),
        ("street.sql", False),
        ("network/010_way.sql", False),
        # Rechte des Prüfdienstes
        ("monitor_role.sql", False),
        # Verlauf der Hinweise
        ("issue_table.sql", False),
        ("issue_record.sql", False),
        # Lage der OSM-Daten
        ("extent_table.sql", False),
        ("extent_record.sql", False),
    ],
)
def test_only_rules_trigger_recalculation(tmp_path, monkeypatch, name, is_rule):
    shutil.copytree(pipeline.SQL_DIR, tmp_path / "sql")
    monkeypatch.setattr(pipeline, "SQL_DIR", tmp_path / "sql")
    before = pipeline._fingerprint(load_parameters())
    with (tmp_path / "sql" / name).open("a") as file:
        file.write("-- geändert\n")
    assert (pipeline._fingerprint(load_parameters()) != before) == is_rule
