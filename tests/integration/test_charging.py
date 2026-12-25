"""Ladesäulen am Parkstreifen reservieren die Plätze daneben (ADR 0022)."""

import pytest

STREET = {"width": "10", "parking__left": "lane", "parking__left__orientation": "parallel"}
CHARGING = (
    "select node_id, length_m, capacity, capacity_source from api.segment"
    " where 'charging' = any(restrictions) order by node_id"
)
TOTAL = "select sum(capacity) from api.segment"
ISSUES = "select osm_id from api.tag_issue where code = 'charging_without_space' order by osm_id"


def near(value):
    return pytest.approx(value, abs=0.1)


def station(osm, x, y=6, **tags):
    return osm.node((x, y), amenity="charging_station", **tags)


def test_station_reserves_spaces_of_the_strip(osm, run):
    """Wie vor der Cantianstraße 14 in Berlin: Querparken, Säule für drei Autos."""
    osm.way(
        (0, 0),
        (100, 0),
        **{**STREET, "parking__left__orientation": "perpendicular"},
        parking__left__fee="yes",
        parking__left__zone="43",
    )
    node = station(osm, 50, capacity="3", access="yes", bicycle="no")
    query = run()
    assert query(CHARGING) == [(node, near(7.5), 3, "estimated")]
    assert query(TOTAL) == [(39,)]
    assert query(
        "select management, parking_rule, restrictions, side, orientation, zone"
        " from api.segment where node_id is not null"
    ) == [("mixed", "reserved", ["charging"], "left", "perpendicular", "43")]
    assert query(ISSUES) == [(node,)]
    # Die Säule ist keine eigens erfasste Parkfläche.
    assert query("select count(*) from api.parking_area") == [(0,)]


@pytest.mark.parametrize(
    ("orientation", "tags", "expected"),
    [
        ("parallel", {"capacity": "1"}, 1),
        ("parallel", {"capacity": "2"}, 2),
        ("parallel", {}, 2),
        ("parallel", {"capacity": "viele"}, 2),
        ("parallel", {"capacity": "22"}, 2),  # Leistung in kW statt Anzahl
        ("parallel", {"capacity": "6", "capacity:motorcar": "2"}, 2),
        ("diagonal", {"capacity": "1"}, 1),
        ("diagonal", {"capacity": "3"}, 3),
        ("perpendicular", {"capacity": "4"}, 4),
    ],
)
def test_number_of_spaces(osm, run, orientation, tags, expected):
    osm.way((0, 0), (100, 0), **{**STREET, "parking__left__orientation": orientation})
    station(osm, 50, **tags)
    assert [row[2] for row in run()(CHARGING)] == [expected]


@pytest.mark.parametrize(
    "tags",
    [
        {"access": "private"},
        {"access": "customers"},
        {"motorcar": "no"},
        {"bicycle": "yes"},
        {"highway": "street_lamp"},
        {"support": "street_lamp"},
        {"operator": "ubitricity"},
        {"level": "-1"},
    ],
)
def test_station_without_reserved_spaces(osm, run, tags):
    osm.way((0, 0), (100, 0), **STREET)
    station(osm, 50, **tags)
    query = run()
    assert query(CHARGING) == []
    assert query(TOTAL) == [(19,)]
    assert query(ISSUES) == []


@pytest.mark.parametrize("kind", ["node", "area", "lot", "street"])
def test_mapped_charging_space_wins(osm, run, kind):
    osm.way((0, 0), (100, 0), **STREET)
    station(osm, 50, capacity="2")
    tags = {"restriction": "charging_only", "capacity": "1"}
    if kind == "node":
        osm.node((56, 5), amenity="parking", parking="lane", **tags)
    elif kind == "area":
        osm.area(53, 5, 5, 2, **tags)
    elif kind == "lot":
        osm.area(53, 9, 5, 5, parking="surface", **tags)
    else:
        osm.way(
            (52, 0), (52, -40), parking__left="lane", parking__left__restriction="charging_only"
        )
    query = run()
    assert query(ISSUES) == []
    assert query("select count(*) from api.segment where node_id is not null") == [
        (int(kind == "node"),)
    ]


@pytest.mark.parametrize(
    "tags",
    [
        {"parking__left": "no"},
        {"parking__left": "separate"},
        {"parking__left__restriction": "loading_only"},
        {"parking__left__disabled": "designated"},
        {"parking__left__orientation": "unknown"},
    ],
)
def test_no_suitable_strip(osm, run, tags):
    osm.way((0, 0), (100, 0), **{**STREET, **tags})
    station(osm, 50)
    query = run()
    assert query(CHARGING) == []
    assert query(ISSUES) == []


def test_far_station_and_station_on_a_lot(osm, run):
    osm.way((0, 0), (100, 0), **STREET)
    station(osm, 20, 15)
    osm.area(40, 6, 40, 20, parking="surface")
    station(osm, 50, 8)
    assert run()(CHARGING) == []


def test_station_in_a_mapped_bay_changes_nothing(osm, run):
    """Eine eigens erfasste Fläche trägt ihre Regeln selbst."""
    osm.way((0, 0), (100, 0), width="10", parking__left="separate")
    osm.area(20, 5, 30, 2, capacity="5")
    station(osm, 35, 7.5)
    query = run()
    assert query(CHARGING) == []
    assert query(TOTAL) == [(5,)]


def test_neighbouring_stations_share_the_strip(osm, run):
    osm.way((0, 0), (100, 0), **STREET)
    first, second = station(osm, 48, capacity="2"), station(osm, 51, capacity="2")
    far = station(osm, 80, capacity="1")
    query = run()
    assert query(CHARGING) == [
        (first, near(20.8), 4, "estimated"),
        (far, near(5.2), 1, "estimated"),
    ]
    assert query(ISSUES) == [(first,), (second,), (far,)]
    assert query("select sum(length_m) from api.segment") == [(near(100),)]


def test_mapped_space_beside_the_station_keeps_its_place(osm, run):
    osm.way((0, 0), (100, 0), **STREET)
    osm.node((58, 5), amenity="parking", parking="lane", disabled="designated")
    station(osm, 50, capacity="2")
    query = run()
    assert query("select sum(length_m) from api.segment") == [(near(100),)]
    assert query("select capacity from api.segment where 'disabled' = any(restrictions)") == [(1,)]


def test_tagged_capacity_of_the_street_is_kept(osm, run):
    osm.way((0, 0), (100, 0), **STREET, parking__left__capacity="20")
    station(osm, 50, capacity="2")
    query = run()
    assert query(TOTAL) == [(20,)]
    assert query("select capacity from api.segment where node_id is not null") == [(2,)]


def test_driveway_stays_free(osm, run):
    osm.way((0, 0), (50, 0), (100, 0), **STREET)
    osm.way((50, 0), (50, 40), highway="service")
    station(osm, 52, capacity="4")
    query = run()
    point = f"st_point({osm.longitude} + 50 / 67910.0, {osm.latitude} + 5 / 111278.0, 4326)"
    assert query(
        f"select count(*) from api.segment where st_dwithin(geom::geography, {point}::geography, 1)"
    ) == [(0,)]
    assert query(CHARGING) != []
