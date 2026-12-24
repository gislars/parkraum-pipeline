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
        return query(f"select name, place from api.search_street('{text}')")  # noqa: S608

    find.query = query
    return find


def test_streets_are_listed_once_per_place(search):
    rows = search.query("select name, place, regions from api.street order by name, place")

    assert rows == [
        ("Alte Karl-Marx-Straße", "West", ["test"]),
        ("Karl-Marx-Straße", "Süd-Öst", ["test"]),
        ("Karl-Marx-Straße", "West", ["test"]),
        ("Müllerweg", "West", ["test"]),
    ]


@pytest.mark.parametrize("text", ["Karl-Marx-Straße", "karl marx str.", "KARLMARXSTRASSE"])
def test_spelling_does_not_matter(search, text):
    # Der längere Teil der Straße zuerst
    assert search(text) == [
        ("Karl-Marx-Straße", "Süd-Öst"),
        ("Karl-Marx-Straße", "West"),
        ("Alte Karl-Marx-Straße", "West"),
    ]


def test_place_narrows_the_search(search):
    assert search("karl marx sued-oest") == [("Karl-Marx-Straße", "Süd-Öst")]
    assert search("mueller test") == [("Müllerweg", "West")]


@pytest.mark.parametrize("text", ["", " - ", "%", "Gibtesnicht"])
def test_nothing_is_found_without_a_match(search, text):
    assert search(text) == []


def test_map_services_may_search(search, conn):
    conn.execute("set role parkraum_reader")
    try:
        assert search("müller") == [("Müllerweg", "West")]
    finally:
        conn.execute("reset role")
