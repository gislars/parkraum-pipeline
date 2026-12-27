"""Haltestellen: 15 m vor und hinter dem Schild, nur auf der richtigen Seite (ADR 0011)."""

import pytest

SUMS = "select side, sum(length_m) from api.segment group by side order by side"
ISSUES = "select osm_type, osm_id, code from api.tag_issue where code = 'stop_without_side'"
LANE = {"parking__both": "lane", "parking__both__orientation": "parallel"}


def near(value):
    return pytest.approx(value, abs=0.5)


def platform(osm, y, x=40, **tags):
    """Bahnsteig, 20 m lang und parallel zur Straße."""
    tags = {"highway": "footway", "public_transport": "platform", **tags}
    return osm.way((x, y), (x + 20, y), **tags)


@pytest.mark.parametrize(
    "tags",
    [
        {"highway": "bus_stop"},
        {"highway": "traffic_sign", "traffic_sign": "DE:224"},
        {"traffic_sign": "DE:237,DE:224,1040-30"},
    ],
)
@pytest.mark.parametrize("side", ["left", "right"])
def test_stop_beside_the_road(osm, run, tags, side):
    osm.way((0, 0), (100, 0), **LANE)
    osm.node((50, 7 if side == "left" else -7), **tags)
    assert dict(run()(SUMS)) == {"left": near(100), "right": near(100), side: near(70)}


def test_other_signs_have_no_effect(osm, run):
    osm.way((0, 0), (100, 0), **LANE)
    osm.node((50, -7), highway="traffic_sign", traffic_sign="DE:2240")
    assert run()(SUMS) == [("left", near(100)), ("right", near(100))]


@pytest.mark.parametrize(("y", "left", "right"), [(-7, 100, 70), (7, 70, 100)])
def test_stop_on_the_road_takes_side_of_its_platform(osm, run, y, left, right):
    osm.way((0, 0), (50, 0), (100, 0), **LANE)
    osm.node((50, 0), highway="bus_stop", public_transport="stop_position")
    platform(osm, y)
    query = run()
    assert query(SUMS) == [("left", near(left)), ("right", near(right))]
    assert query(ISSUES) == []


def test_stop_on_the_road_without_platform_is_reported(osm, run):
    osm.way((0, 0), (50, 0), (100, 0), **LANE)
    stop = osm.node((50, 0), highway="bus_stop")
    query = run()
    assert query(SUMS) == [("left", near(100)), ("right", near(100))]
    assert query(ISSUES) == [("N", stop, "stop_without_side")]


@pytest.mark.parametrize(
    "tags",
    [
        {"subway": "yes"},
        {"subway": "yes", "layer": "1", "level": "1"},  # Hochbahn
        {"railway": "platform", "train": "yes"},
        {"railway": "platform", "light_rail": "yes"},
        {"layer": "-2"},
        {"level": "-2;-1"},
        {"location": "underground"},
        {"tunnel": "yes"},
    ],
)
@pytest.mark.parametrize("y", [0, 3])  # genau unter der Haltestelle oder auf der falschen Seite
def test_rail_platform_does_not_show_the_side(osm, run, tags, y):
    osm.way((0, 0), (50, 0), (100, 0), **LANE)
    osm.node((50, 0), highway="bus_stop", public_transport="stop_position")
    platform(osm, y, **tags)
    platform(osm, -7)
    query = run()
    assert query(SUMS) == [("left", near(100)), ("right", near(70))]
    assert query(ISSUES) == []


def test_bus_platform_in_an_underpass_shows_the_side(osm, run):
    osm.way((0, 0), (50, 0), (100, 0), **LANE)
    osm.node((50, 0), highway="bus_stop", public_transport="stop_position")
    platform(osm, -7, highway="platform", bus="yes", layer="-1")
    assert run()(SUMS) == [("left", near(100)), ("right", near(70))]


@pytest.mark.parametrize(
    ("tags", "is_reported"),
    [
        ({"parking__both": "no"}, False),
        ({}, False),
        ({"parking__both": "street_side"}, False),
        ({"parking__left": "lane", "parking__right": "no"}, True),
    ],
)
def test_missing_side_is_only_reported_where_it_matters(osm, run, tags, is_reported):
    osm.way((0, 0), (50, 0), (100, 0), **tags)
    osm.node((50, 0), highway="bus_stop")
    assert len(run()(ISSUES)) == is_reported


@pytest.mark.parametrize(
    ("x", "text"),
    [
        (90, "der nächste Bahnsteig ist 41 m entfernt"),
        (200, "kein Bahnsteig in der Nähe"),
    ],
)
def test_hint_names_the_distance_to_the_platform(osm, run, x, text):
    osm.way((0, 0), (50, 0), (100, 0), **LANE)
    osm.node((50, 0), highway="bus_stop")
    platform(osm, -7, x=x)
    platform(osm, 0, x=45, subway="yes")
    details = "select detail from api.tag_issue where code = 'stop_without_side'"
    assert run()(details) == [(f"Haltestelle auf der Straßenlinie, {text}",)]


def test_missing_side_matters_for_the_next_way(osm, run):
    osm.way((0, 0), (45, 0), **LANE)
    osm.way((45, 0), (50, 0), (100, 0), parking__both="no")
    osm.node((50, 0), highway="bus_stop")
    assert len(run()(ISSUES)) == 1


@pytest.mark.parametrize(
    ("platform_y", "right"),
    [
        (-7, 70),
        (-1, 100),  # Bahnsteig in der Straßenmitte
    ],
)
def test_tram_counts_only_at_the_kerb(osm, run, platform_y, right):
    osm.way((0, 0), (100, 0), width="11", **LANE)
    osm.node((50, platform_y - 4), railway="tram_stop")
    platform(osm, platform_y)
    assert run()(SUMS) == [("left", near(100)), ("right", near(right))]


def test_parking_bays_stay(osm, run):
    """In Buchten und Parkflächen ist der Platz schon so eingezeichnet, wie er ist."""
    osm.way((0, 0), (100, 0), parking__right="street_side")
    osm.node((50, -7), highway="bus_stop")
    osm.way((0, 200), (100, 200), parking__right="separate")
    osm.area(10, 193, 80, 2)
    osm.node((50, 193), highway="bus_stop")
    query = run()
    assert query(
        "select way_id is null, area_id is null, length_m from api.segment order by 3"
    ) == [
        (False, False, near(80)),
        (False, True, near(100)),
    ]


@pytest.mark.parametrize("is_reversed", [False, True])
def test_stop_reaches_into_the_next_way(osm, run, is_reversed):
    osm.way((0, 0), (45, 0), **LANE)
    points = [(45, 0), (100, 0)]
    osm.way(*(reversed(points) if is_reversed else points), **LANE)
    osm.node((50, -7), highway="bus_stop")
    query = run()
    total = "select sum(length_m) from api.segment where st_y(st_centroid(geom))"
    assert query(f"{total} < {osm.latitude}") == [(near(70),)]
    assert query(f"{total} > {osm.latitude}") == [(near(100),)]


@pytest.mark.parametrize("service", ["driveway", "emergency_access"])
def test_service_road_does_not_attract_the_stop(osm, run, service):
    osm.way((0, 0), (48, 0), (100, 0), **LANE)
    osm.way((48, 0), (48, -40), highway="service", service=service)
    osm.node((50, -7), highway="bus_stop")
    left, right = run()(SUMS)
    assert left == ("left", near(100))
    assert right == ("right", near(70))


def test_stop_on_service_road_belongs_there(osm, run):
    osm.way((0, 0), (100, 0), **LANE)
    osm.way((0, -15), (50, -15), (100, -15), highway="service")
    osm.node((50, -15), highway="bus_stop")
    platform(osm, -11)
    assert run()(SUMS) == [("left", near(100)), ("right", near(100))]
