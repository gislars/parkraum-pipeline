"""Fußgängerzonen (ADR 0018)."""

import pytest

STATUS = "select side, status from api.kerb_line order by way_id, side"
LANE = {"width": "10", "parking__left": "lane", "parking__left__orientation": "parallel"}


def near(value):
    return pytest.approx(value, abs=0.2)


def test_missing_tags_are_not_a_gap(osm, run, command):
    osm.way((0, 0), (100, 0), highway="pedestrian")
    osm.way((0, 200), (100, 200), parking__left="no")
    query = run()
    assert query(STATUS) == [
        ("left", "not_expected"),
        ("right", "not_expected"),
        ("left", "no_parking"),
        ("right", "unknown"),
    ]
    # Die Quote zählt nur Straßenseiten, an denen Angaben zu erwarten sind.
    assert "50.0 % der Straßenseiten" in command("status")[1]


def test_mapped_parking_still_counts(osm, run):
    osm.way((0, 0), (100, 0), highway="pedestrian", **LANE)
    query = run()
    assert query(STATUS) == [("left", "parking"), ("right", "not_expected")]
    assert query("select capacity from api.segment") == [(19,)]


def test_mapped_area_still_counts(osm, run):
    osm.way((0, 0), (100, 0), highway="pedestrian")
    area = osm.area(20, 3, 30, 2)
    assert run()("select area_id, capacity from api.segment") == [(area, 5)]


@pytest.mark.parametrize(("tags", "width"), [({}, 5), ({"width": "8"}, 8)])
def test_junction_keeps_five_meters_clear(osm, run, tags, width):
    """Frei bleiben die Breite der Fußgängerzone und 5 m auf jeder Seite."""
    osm.way((0, 0), (50, 0), (100, 0), **LANE)
    osm.way((50, 0), (50, 80), highway="pedestrian", **tags)
    assert run()("select sum(length_m) from api.segment") == [(near(100 - width - 10),)]
