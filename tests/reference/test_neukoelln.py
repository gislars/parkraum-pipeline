"""Verschiebt eine Änderung Ergebnisse in einem echten Stadtteil?"""

import json

import pytest

from tests.reference import neukoelln


@pytest.mark.skipif(not neukoelln.SOURCE.exists(), reason=f"{neukoelln.SOURCE} fehlt, siehe README")
def test_result_matches_reference(conn):
    neukoelln.load(conn)
    neukoelln.calculate(conn)
    found = neukoelln.figures(conn)
    expected = json.loads(neukoelln.EXPECTED.read_text(encoding="utf-8"))
    changes = []
    for title in expected | found:
        old, new = expected.get(title, {}), found.get(title, {})
        changes += [
            f"  {title} | {name}: {old.get(name)} → {new.get(name)}"
            for name in old | new
            if old.get(name) != new.get(name)
        ]
    assert not changes, (
        "Das Ergebnis weicht von den Sollwerten ab:\n"
        + "\n".join(changes)
        + "\nGewollt? Dann `make reference` ausführen und die Änderung mit einchecken."
    )
