"""Straßenverzeichnis und Suche (api.street, api.search_street)."""

import pytest


def rectangle(west, east):
    return (west, -200), (east, -200), (east, 200), (west, 200)


@pytest.fixture
def search(osm, run, command):
    osm.boundary("Stadt", *rectangle(-100, 300), admin_level="8")
    osm.boundary("West", *rectangle(-100, 100), admin_level="10")
    osm.boundary("Süd-Öst", *rectangle(100, 300), admin_level="10")
    osm.way((-80, 0), (0, 0), name="Karl-Marx-Straße")
    osm.way((0, 0), (80, 0), name="Karl-Marx-Straße")
    osm.way((110, 0), (290, 0), name="Karl-Marx-Straße")
    osm.way((-80, 50), (80, 50), name="Alte Karl-Marx-Straße")
    osm.way((-80, 100), (80, 100), name="Müllerweg")
    osm.way((-80, 150), (80, 150))
    query = run()
    assert command("statistics")[0] == 0

    def find(text):
        return query(f"select name, place from api.search_street('{text}')")

    find.query = query
    return find


def test_directory_and_search(search, conn):
    # Jede Straße steht einmal je Ort.
    rows = search.query("select name, place, regions from api.street order by name, place")

    assert rows == [
        ("Alte Karl-Marx-Straße", "West", ["test"]),
        ("Karl-Marx-Straße", "Süd-Öst", ["test"]),
        ("Karl-Marx-Straße", "West", ["test"]),
        ("Müllerweg", "West", ["test"]),
    ]

    # Der längere Teil der Straße zuerst
    streets = [
        ("Karl-Marx-Straße", "Süd-Öst"),
        ("Karl-Marx-Straße", "West"),
        ("Alte Karl-Marx-Straße", "West"),
    ]
    for text in ("Karl-Marx-Straße", "karl marx str.", "KARLMARXSTRASSE"):
        assert search(text) == streets, text
    # Der Ort grenzt die Suche ein.
    assert search("karl marx sued-oest") == [("Karl-Marx-Straße", "Süd-Öst")]
    assert search("mueller test") == [("Müllerweg", "West")]
    for text in ("", " - ", "%", "Gibtesnicht"):
        assert search(text) == [], text
    # Kartendienste dürfen suchen.
    conn.execute("set role parkraum_reader")
    assert search("müller") == [("Müllerweg", "West")]


def test_directory_does_not_depend_on_the_order_of_rows(search, conn, command):
    """Jeder Lauf schreibt die Bordsteine in anderer Reihenfolge, das Verzeichnis bleibt gleich."""
    directory = "select id, kerb_m, st_astext(geom) from core.street order by id"
    before = search.query(directory)
    conn.execute(
        "create temporary table shuffled as select * from core.kerb_line;"
        " delete from core.kerb_line;"
        " insert into core.kerb_line select * from shuffled order by id desc"
    )
    assert command("statistics")[0] == 0
    assert search.query(directory) == before
