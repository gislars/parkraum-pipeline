"""Fachliche Regeln, geprüft vom OSM-Tag bis zur Ausgabetabelle."""

import pytest

PARALLEL = {"parking__both": "lane", "parking__both__orientation": "parallel"}
SEGMENTS = "select side, length_m, capacity from api.segment order by side, id"


def lengths(rows, side):
    return sorted(round(row[1], 1) for row in rows if row[0] == side)


def test_straight_street(osm, run):
    osm.way((0, 0), (100, 0), **PARALLEL)
    query = run()
    rows = query(SEGMENTS)
    assert [row[0] for row in rows] == ["left", "right"]
    for _, length, capacity in rows:
        assert length == pytest.approx(100, abs=0.2)
        assert capacity == 19  # (100 - 4,4) / 5,2 + 1
    assert query("select count(*) from api.space") == [(38,)]


def test_kerb_lies_at_edge_of_carriageway(osm, run):
    osm.way((0, 0), (100, 0), width="8", parking__left="lane")
    rows = run()(
        "select k.side, st_y(st_centroid(k.geom)) - st_y(st_centroid(r.geom))"
        " from core.kerb_line k join core.road r using (way_id) order by 1"
    )
    assert rows[0] == ("left", pytest.approx(4, abs=0.05))
    assert rows[1] == ("right", pytest.approx(-4, abs=0.05))


@pytest.mark.parametrize(
    ("orientation", "capacity", "angle"),
    [("parallel", 1, 90), ("diagonal", 2, 135), ("perpendicular", 4, 180)],
)
def test_only_whole_vehicles_count(osm, run, orientation, capacity, angle):
    osm.way((0, 0), (9.4, 0), parking__left="lane", parking__left__orientation=orientation)
    query = run()
    assert query("select capacity from api.segment") == [(capacity,)]
    assert query("select distinct round(angle_deg::numeric) from api.space") == [(angle,)]


def test_side_street_clears_only_its_own_side(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, 0), (100, -80))
    rows = run()(SEGMENTS)
    assert lengths(rows, "left") == [pytest.approx(200, abs=0.3)]
    # halbe Breite 5,5 m + 5 m Abstand auf jeder Seite der Einmündung
    assert lengths(rows, "right") == [pytest.approx(89.5, abs=0.3)] * 2


def test_split_way_is_not_a_junction(osm, run):
    osm.way((0, 0), (100, 0), name="A-Straße", **PARALLEL)
    osm.way((100, 0), (200, 0), name="B-Straße", **PARALLEL)
    query = run()
    assert query("select count(*) from core.junction") == [(0,)]
    assert lengths(query(SEGMENTS), "left") == [pytest.approx(100, abs=0.2)] * 2


def test_parallel_carriageway_does_not_erase_parking(osm, run):
    osm.way((0, 0), (0, 200), **PARALLEL)
    osm.way((12, 0), (12, 200))
    osm.way((0, 0), (12, 0))
    osm.way((0, 0), (-50, 0))
    total = run()("select sum(length_m) from api.segment")[0][0]
    assert total > 370


def test_driveway_uses_its_width(osm, run):
    osm.way((0, 0), (50, 0), (100, 0), **PARALLEL)
    osm.way((50, 0), (50, 30), highway="service", service="driveway")
    query = run()
    rows = query(SEGMENTS)
    assert lengths(rows, "left") == [pytest.approx(48, abs=0.2)] * 2
    assert lengths(rows, "right") == [pytest.approx(100, abs=0.2)]
    assert query("select distinct reason from core.cutout") == [("driveway",)]


@pytest.mark.parametrize(
    ("tags", "left", "right"),
    [
        ({"crossing": "zebra"}, 91, 91),
        ({"crossing": "marked"}, 96, 96),
        ({"crossing:kerb_extension": "left"}, 94, 95),
        ({"highway": "traffic_signals", "traffic_signals:direction": "forward"}, 100, 80),
    ],
)
def test_crossings(osm, run, tags, left, right):
    osm.way((0, 0), (50, 0), (100, 0), **PARALLEL)
    osm.node((50, 0), **{"highway": "crossing", **tags})
    rows = run()(SEGMENTS)
    assert sum(lengths(rows, "left")) == pytest.approx(left, abs=0.4)
    assert sum(lengths(rows, "right")) == pytest.approx(right, abs=0.4)


def test_tagged_capacity_is_distributed_exactly(osm, run):
    osm.way(
        (0, 0), (20, 0), (50, 0), (100, 0),
        parking__left="lane", parking__left__orientation="parallel", parking__left__capacity="10",
    )  # fmt: skip
    for x in (20, 50):
        osm.way((x, 0), (x, 30), highway="service")
    rows = run()("select capacity, capacity_source from api.segment order by length_m")
    assert len(rows) == 3
    assert sum(row[0] for row in rows) == 10
    assert {row[1] for row in rows} == {"tag"}


def test_status_of_each_side(osm, run):
    osm.way((0, 0), (100, 0), parking__left="separate", parking__right="no")
    osm.way((0, 200), (100, 200), parking__left="on_kerb")
    osm.way((0, 400), (100, 400), highway="service")
    query = run()
    assert query("select side, status from api.kerb_line order by way_id, side") == [
        ("left", "separate"),
        ("right", "no_parking"),
        ("left", "parking"),
        ("right", "unknown"),
    ]
    assert query("select capacity, capacity_source from api.segment") == [(None, None)]
    assert query("select code from api.tag_issue") == [("orientation_unusable",)]
