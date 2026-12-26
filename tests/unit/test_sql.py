"""Inserts nennen ihre Spalten, sonst fiele eine Vertauschung gleicher Typen nicht auf."""

import re

import pytest

from parkraum.database import SQL_DIR

FILES = sorted(SQL_DIR.rglob("*.sql"))
INSERT = re.compile(r"insert into\s+([\w.]+)\s*(?:\(([^)]*)\))?")


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_inserts_name_their_columns(path):
    missing = [table for table, columns in INSERT.findall(path.read_text()) if not columns]
    assert missing == []


def test_statistics_are_filled_in_the_named_order():
    text = (SQL_DIR / "statistics.sql").read_text()
    columns = dict(INSERT.findall(text))["core.statistics"].replace(",", " ").split()
    last = text[text.rindex("\nselect\n") : text.rindex("\nfrom place\n")]
    # Je Ausdruck der Name hinter `as`, sonst der hinter dem Punkt
    names = re.findall(r"(?:\bas |^    \w+\.)(\w+),?$", last, re.MULTILINE)
    assert names == columns
