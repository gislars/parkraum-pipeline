"""Spaltenlisten, bei denen ein Fehler sonst nicht auffiele."""

import re

import pytest

from parkraum.database import SQL_DIR

FILES = sorted(SQL_DIR.rglob("*.sql"))
INSERT = re.compile(r"insert into\s+([\w.]+)\s*(?:\(([^)]*)\))?")


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_inserts_name_their_columns(path):
    """Sonst bliebe eine Vertauschung gleicher Typen unbemerkt."""
    missing = [table for table, columns in INSERT.findall(path.read_text()) if not columns]
    assert missing == []


def test_statistics_are_filled_in_the_named_order():
    text = (SQL_DIR / "statistics.sql").read_text()
    columns = dict(INSERT.findall(text))["core.statistics"].replace(",", " ").split()
    last = text[text.rindex("\nselect\n") : text.rindex("\nfrom place\n")]
    # Je Ausdruck der Name hinter `as`, sonst der hinter dem Punkt
    names = re.findall(r"(?:\bas |^    \w+\.)(\w+),?$", last, re.MULTILINE)
    assert names == columns


def test_strips_continue_under_the_same_rules_everywhere():
    """`meta.strip_chain` lädt die Ways, über die Stufe 060 Streifen gemeinsam zählt."""
    loaded, counted = (
        re.search(r"row\(([^)]*)\) as rules", (SQL_DIR / name).read_text())[1]
        for name in ("setup.sql", "stages/060_segment.sql")
    )
    assert loaded.replace("ps.", "").split() == counted.split()

    # Neben den Regeln gibt es an einem Streifen nur Nummern, Lage und Zahl der Plätze.
    stage = (SQL_DIR / "stages/041_charging.sql").read_text()
    columns = dict(INSERT.findall(stage))["strip"].replace(",", " ").split()
    others = {"id", "capacity_group", "cell_x", "cell_y", "is_output", "kerb_line_id"}
    others |= {"node_id", "row_no", "orientation", "capacity_tagged", "geom"}
    assert set(columns) - others == set(counted.replace(",", " ").split())
