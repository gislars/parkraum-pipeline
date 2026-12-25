"""Carsharing-Stationen und reservierte Plätze (ADR 0019)."""

import pytest

BOTH = {"width": "10", "parking__both": "lane", "parking__both__orientation": "parallel"}
RESERVED = {"parking": "lane", "access": "no", "car_sharing": "designated"}
ISSUES = (
    "select osm_type, osm_id from api.tag_issue"
    " where code = 'car_sharing_without_space' order by osm_id"
)
TOTAL = "select sum(capacity) from api.segment"


def test_station_is_reported_but_does_not_count(osm, run):
    osm.way((0, 0), (100, 0), **BOTH)
    node = osm.node((50, 7), amenity="car_sharing", capacity="2")
    query = run()
    assert query(ISSUES) == [("N", node)]
    assert query(TOTAL) == [(38,)]


def test_station_mapped_as_area(osm, run):
    osm.way((0, 0), (100, 0), **BOTH)
    area = osm.area(50, 6, 10, 3, amenity="car_sharing", parking="")
    assert run()(ISSUES) == [("W", area)]


@pytest.mark.parametrize("kind", ["node", "area", "street"])
def test_mapped_space_belongs_to_the_station(osm, run, kind):
    """Der Platz zählt und trägt seine Klasse, die Station bleibt ohne Meldung."""
    if kind == "street":
        osm.way((0, 0), (100, 0), width="10", parking__left="no")
        osm.tag(
            osm.way((100, 0), (120, 0), width="10"),
            **{"parking:left": "lane", "parking:left:access": "no"},
            **{"parking:left:car_sharing": "designated"},
        )
        osm.node((110, 6), amenity="car_sharing")
    else:
        osm.way((0, 0), (100, 0), **BOTH)
        osm.node((50, 7), amenity="car_sharing")
        if kind == "node":
            osm.node((58, 5), amenity="parking", capacity="1", **RESERVED)
        else:
            osm.area(55, 5, 6, 2, capacity="1", **RESERVED)
    query = run()
    assert query(ISSUES) == []
    rows = query("select count(*) from api.segment where 'car_sharing' = any(restrictions)")
    assert rows == [(1,)]


def test_space_further_away_belongs_to_another_station(osm, run):
    osm.way((0, 0), (100, 0), **BOTH)
    node = osm.node((50, 7), amenity="car_sharing")
    osm.node((80, 5), amenity="parking", capacity="1", **RESERVED)
    assert run()(ISSUES) == [("N", node)]


def test_station_without_a_strip_is_not_reported(osm, run):
    osm.way((0, 0), (100, 0), **BOTH)
    osm.node((50, 20), amenity="car_sharing")  # zu weit weg
    osm.way((0, 200), (100, 200), width="10", parking__both="no")
    osm.node((50, 207), amenity="car_sharing")
    assert run()(ISSUES) == []


def test_station_on_a_parking_lot_is_not_reported(osm, run):
    osm.way((0, 0), (100, 0), **BOTH)
    osm.area(40, 6, 40, 20, parking="surface")
    osm.node((50, 8), amenity="car_sharing")
    assert run()(ISSUES) == []


def test_station_between_two_streets_is_reported_once(osm, run):
    osm.way((0, 0), (100, 0), **BOTH)
    osm.way((0, 16), (100, 16), **BOTH)
    node = osm.node((50, 8), amenity="car_sharing")
    assert run()(ISSUES) == [("N", node)]
