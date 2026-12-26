"""Einzelne Stellplätze an der Straße (ADR 0016)."""

import pytest

from tests.integration.conftest import calculate
from tests.integration.osm import OsmFile

STREET = {"width": "10", "parking__left": "lane", "parking__left__orientation": "parallel"}
POINTS = (
    "select node_id, side, length_m, capacity, capacity_source from api.segment"
    " where node_id is not null order by node_id"
)
REST = "select length_m from api.segment where node_id is null order by length_m"


def near(value):
    return pytest.approx(value, abs=0.1)


def space(osm, x, y=5, **tags):
    return osm.node((x, y), **{"amenity": "parking", "parking": "lane", **tags})


def test_point_replaces_part_of_the_strip(osm, run):
    street = osm.way((0, 0), (100, 0), **STREET)
    node = space(osm, 50, capacity="1", disabled="private", access="no")
    query = run()
    assert query(POINTS) == [(node, "left", near(7), 1, "tag")]
    assert query(REST) == [(near(46.5),), (near(46.5),)]
    assert query(
        "select way_id, area_id, restrictions, access_type from api.segment"
        " where node_id is not null"
    ) == [(street, None, ["disabled_private"], "public")]
    assert query(
        "select count(*) from api.space as p join api.segment as s on p.segment_id = s.id"
        " where s.node_id is not null"
    ) == [(1,)]


@pytest.mark.parametrize(
    ("orientation", "tags", "expected"),
    [
        ("parallel", {}, (5.2, 1)),
        ("parallel", {"capacity": "2"}, (10.4, 2)),
        ("parallel", {"disabled": "designated"}, (7, 1)),
        ("parallel", {"parking_space": "disabled", "capacity": "2"}, (14, 2)),
        ("parallel", {"disabled:conditional": "designated @ (Mo-Fr 08:00-18:00)"}, (7, 1)),
        ("diagonal", {}, (3.1, 1)),
        ("diagonal", {"disabled": "designated"}, (4.33, 1)),
        ("perpendicular", {}, (2.5, 1)),
        ("perpendicular", {"disabled": "designated"}, (3.5, 1)),
    ],
)
def test_length_by_orientation(osm, run, orientation, tags, expected):
    """Fehlt die Ausrichtung am Punkt, gilt die des Parkstreifens."""
    osm.way((0, 0), (100, 0), **{**STREET, "parking__left__orientation": orientation})
    space(osm, 50, **tags)
    rows = run()(
        "select orientation, length_m, capacity from api.segment where node_id is not null"
    )
    length, capacity = expected
    assert rows == [(orientation, near(length), capacity)]


def test_own_orientation_wins(osm, run):
    osm.way((0, 0), (100, 0), **STREET)
    space(osm, 50, orientation="perpendicular", disabled="designated")
    assert run()(POINTS)[0][2] == near(3.5)


@pytest.mark.parametrize("tags", [{}, {"parking__left": "no"}, {"parking__left": "separate"}])
def test_point_counts_without_a_strip(osm, run, tags):
    osm.way((0, 0), (100, 0), width="10", **tags)
    node = space(osm, 50)
    query = run()
    assert query(POINTS) == [(node, "left", near(5.2), 1, "estimated")]
    assert query("select orientation from api.segment") == [("parallel",)]


def test_point_near_the_end_stays_on_its_way(osm, run):
    osm.way((0, 0), (100, 0), **STREET)
    space(osm, 99, disabled="designated")
    query = run()
    assert query(POINTS)[0][2] == near(7)
    assert query(REST) == [(near(93),)]


def test_far_point_is_reported_instead(osm, run):
    osm.way((0, 0), (100, 0), **STREET)
    node = space(osm, 50, 15)
    query = run()
    assert query(POINTS) == []
    assert query("select osm_type, osm_id, code from api.tag_issue where osm_type = 'N'") == [
        ("N", node, "area_without_road")
    ]


def test_private_point_takes_up_space_only(osm, run):
    osm.way((0, 0), (100, 0), **STREET)
    space(osm, 50, access="private")
    query = run()
    assert query(POINTS) == []
    assert query(REST) == [(near(47.4),), (near(47.4),)]


@pytest.mark.parametrize("y", [6, 8])
def test_point_in_or_beside_an_area_is_the_same_space(osm, run, y):
    osm.way((0, 0), (100, 0), width="10", parking__left="separate")
    osm.area(20, 5, 30, 2, parking="lane")
    space(osm, 35, y)
    query = run()
    assert query(POINTS) == []
    assert query("select sum(capacity) from api.segment") == [(5,)]


def test_point_beside_an_area_in_another_cell(conn, tmp_path, monkeypatch):
    """Zwischen Fläche und Punkt liegt eine Kachelgrenze, beide Kacheln werden einzeln berechnet."""
    monkeypatch.setattr("parkraum.pipeline.BATCH_SIZE", 1)
    osm = OsmFile(east=7930.7)  # die Grenze bei 15,1171875° Ost liegt dann bei x = 27,5
    osm.way((0, 0), (100, 0), width="10", parking__left="separate")
    osm.area(20, 5, 30, 2, parking="lane")
    space(osm, 35, 8)
    calculate(conn, osm.write(tmp_path / "test.osm"))
    cells = "select count(distinct meta.cell_x(geom)) from osm.parking_area"
    assert conn.execute(cells).fetchall() == [(2,)]
    assert conn.execute(POINTS).fetchall() == []
    assert conn.execute("select sum(capacity) from api.segment").fetchall() == [(5,)]


def test_mapped_spaces_in_a_lot_are_not_street_parking(osm, run):
    osm.way((0, 0), (100, 0), width="10")
    osm.area(20, 6, 40, 20, parking="surface")
    space(osm, 35, 8, amenity="parking_space")
    assert run()("select count(*) from api.segment") == [(0,)]


def test_tree_with_tags_of_its_bay_is_no_space(osm, run):
    osm.way((0, 0), (100, 0), **STREET)
    space(osm, 50, natural="tree")
    assert run()(POINTS) == []


def test_space_mapped_as_area(osm, run):
    """Außerhalb einer Parkfläche zählt sie, innerhalb ist sie schon mitgezählt."""
    osm.way((0, 0), (100, 0), width="10", parking__left="separate")
    alone = osm.area(10, 5, 5, 2, amenity="parking_space")
    street_side = osm.area(40, 5, 30, 2)
    osm.area(45, 5, 5, 2, amenity="parking_space")
    query = run()
    assert query("select area_id, capacity from api.segment order by area_id") == [
        (alone, 1),
        (street_side, 5),
    ]
    assert query("select count(*) from api.parking_lot") == [(0,)]
