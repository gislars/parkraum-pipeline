"""Separat erfasste Parkflächen. Die Straße ist 10 m breit, der Bordstein liegt bei y = ±5."""

from itertools import pairwise

import pytest

SEPARATE = {"width": "10", "parking__left": "separate"}
SEGMENTS = "select side, length_m, capacity, capacity_source from api.segment order by side, id"


def near(value):
    return pytest.approx(value, abs=0.3)


def test_area_becomes_segment_on_its_side(osm, run):
    street = osm.way((0, 0), (100, 0), **SEPARATE)
    area = osm.area(20, 5, 30, 2, access="no", disabled="private")
    query = run()
    assert query(SEGMENTS) == [("left", near(30), 5, "estimated")]
    assert query("select way_id, area_id, access, disabled from api.segment") == [
        (street, area, "no", "private")
    ]
    assert query("select count(*) from api.space") == [(5,)]


@pytest.mark.parametrize(
    ("street", "area", "expected"),
    [
        ({}, {"operator:type": "private"}, "private"),
        ({"operator:type": "public"}, {"operator:type": "private"}, "private"),
        ({"operator:type": "private"}, {}, "private"),
        ({}, {}, None),
    ],
)
def test_operator_of_area_precedes_street(osm, run, street, area, expected):
    osm.way((0, 0), (100, 0), **SEPARATE, **street)
    osm.area(20, 5, 30, 2, **area)
    assert run()("select operator_type from api.segment") == [(expected,)]


def test_area_replaces_strip_of_the_street(osm, run):
    osm.way((0, 0), (100, 0), width="10", parking__left="lane")
    osm.area(40, 4, 10, 2, parking="lane", capacity="1")
    rows = run()("select area_id is null, length_m from api.segment order by length_m")
    assert rows == [(False, near(10)), (True, near(40)), (True, near(50))]


@pytest.mark.parametrize("tags", [{"access": "private"}, {"taxi": "designated"}])
def test_uncounted_area_still_takes_up_space(osm, run, tags):
    osm.way((0, 0), (100, 0), width="10", parking__left="lane")
    osm.area(40, 4, 10, 2, parking="lane", **tags)
    rows = run()("select area_id, length_m from api.segment order by length_m")
    assert rows == [(None, near(40)), (None, near(50))]


@pytest.mark.parametrize(
    ("position", "left", "right"),
    [("lane", 6.2, -9.2), ("half_on_kerb", 5.7, -9.7), ("street_side", 5.2, -10.2)],
)
def test_area_on_the_carriageway_takes_up_its_width(osm, run, position, left, right):
    """Emilie-Mosse-Straße in Berlin: Neben dem Taxistand auf der Fahrbahn sprang der Bordstein."""
    beside = {
        "width": "15.4",
        "parking__right": "lane",
        "parking__right__orientation": "perpendicular",
    }
    before = osm.way(
        (0, 0), (50, 0), **beside, parking__left="lane", parking__left__orientation="parallel"
    )
    along = osm.way((50, 0), (80, 0), **beside, parking__left="separate")
    osm.area(55, 4.2, 20, 2, parking=position, access="no", taxi="designated")
    query = run()
    offsets = "select side, round(offset_m::numeric, 1)::float from core.kerb_line where way_id = "
    assert dict(query(f"{offsets}{before}")) == {"left": 6.2, "right": -9.2}
    assert dict(query(f"{offsets}{along}")) == {"left": left, "right": right}


@pytest.mark.parametrize("is_reversed", [False, True])
def test_area_spans_several_ways(osm, run, is_reversed):
    """Früher lagen hier Linien doppelt oder fehlten (#48)."""
    osm.way((0, 0), (50, 0), **SEPARATE)
    if is_reversed:
        osm.way((60, 0), (50, 0), width="10", parking__right="separate")
    else:
        osm.way((50, 0), (60, 0), **SEPARATE)
    osm.way((60, 0), (100, 0), **SEPARATE)
    osm.area(18, 5, 60, 2)
    query = run()
    assert query(SEGMENTS) == [("left", near(60), 11, "estimated")]
    assert query("select st_issimple(geom) from core.segment") == [(True,)]


def test_area_does_not_continue_around_the_corner(osm, run):
    osm.way((0, 0), (50, 0), **SEPARATE)
    osm.way((50, 0), (50, 60), **SEPARATE)
    osm.area(20, 5, 24, 2)
    assert run()(SEGMENTS) == [("left", near(24), 4, "estimated")]


@pytest.mark.parametrize("side", ["left", "right"])
def test_bend_between_ways_is_not_counted_twice(osm, run, side):
    osm.way((0, 0), (50, 0), width="10", **{f"parking:{side}": "separate"})
    osm.way((50, 0), (90, 30), width="10", **{f"parking:{side}": "separate"})
    osm.area(30, 5 if side == "left" else -9, 40, 4)
    length = run()("select length_m, st_issimple(geom) from core.segment")
    assert length == [(pytest.approx(37, abs=4), True)]


def test_two_areas_at_one_street_stay_separate(osm, run):
    """Früher wurde der Streifen dadurch doppelt so lang wie die Straße (Ilsestraße)."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(10, 5, 30, 2)
    osm.area(60, 5, 30, 2)
    assert run()(SEGMENTS) == [("left", near(30), 5, "estimated")] * 2


def test_area_keeps_mapped_distance_to_junction(osm, run):
    osm.way((0, 0), (50, 0), (100, 0), **SEPARATE)
    osm.way((50, 0), (50, 60))
    osm.area(10, 5, 32, 2)
    assert run()(SEGMENTS) == [("left", near(32), 6, "estimated")]


def test_driveway_and_crossing_divide_only_areas_they_pass(osm, run):
    osm.way((0, 0), (30, 0), (52, 0), (70, 0), (100, 0), **SEPARATE)
    osm.way((30, 0), (30, 40), highway="service")
    osm.node((70, 0), highway="crossing", crossing="marked")
    osm.node((52, 0), highway="crossing", crossing="marked")
    osm.area(10, 5, 41, 2, capacity="7")  # endet 1 m vor der Querung bei 52
    osm.area(60, 5, 20, 2)
    query = run()
    rows = query("select length_m, capacity from api.segment order by area_id, id")
    assert [row[0] for row in rows] == [near(18), near(19), near(8), near(8)]
    assert rows[0][1] + rows[1][1] == 7


@pytest.mark.parametrize(("depth", "rows"), [(6, 1), (10, 2)])
def test_median(osm, run, depth, rows):
    """Der Mittelstreifen liegt zwischen den Fahrbahnen, eine zweite Reihe braucht Tiefe."""
    osm.way((0, 0), (100, 0), width="6")
    osm.way((100, depth + 6), (0, depth + 6), width="6")
    osm.area(20, 3, 20, depth, orientation="perpendicular", location="median", capacity="13")
    query = run()
    result = query("select way_id, length_m, capacity from api.segment")
    assert len({row[0] for row in result}) == len(result) == rows
    assert all(row[1] == near(20) for row in result)
    assert sum(row[2] for row in result) == 13


def test_small_area_holds_one_vehicle(osm, run):
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(20, 5, 4, 2)
    assert run()(SEGMENTS) == [("left", near(4), 1, "estimated")]


def test_area_without_road_is_reported(osm, run):
    osm.way((0, 0), (100, 0), **SEPARATE)
    area = osm.area(20, 60, 30, 2)
    query = run()
    assert query(SEGMENTS) == []
    assert query("select osm_type, osm_id, code from api.tag_issue where side is null") == [
        ("W", area, "area_without_road")
    ]


def test_area_beyond_the_tagged_width_is_reported(osm, run):
    """Bernhard-Weiß-Straße in Berlin: parking=lane, laut width aber neben der Fahrbahn."""
    lane = {"parking": "lane"}
    narrow = osm.way((0, 0), (100, 0), width="7.4")
    # Ragt 10 cm auf die Fahrbahn, der Rand liegt bei y = 3,7.
    beyond = osm.area(20, 3.6, 30, 2, **lane)
    # Ragt nur teilweise hinaus, liegt innen am Rand oder ist eine Parkbucht.
    osm.area(60, 3, 30, 2, **lane)
    osm.area(20, -3.7, 30, 2, **lane)
    osm.area(60, -7, 30, 2, parking="street_side")
    # Die Breite ist nur angenommen.
    osm.way((0, 200), (100, 200))
    osm.area(20, 206, 30, 2, **lane)
    # Reicht bis neben einen breiteren Way, dort liegt sie auf der Fahrbahn.
    osm.way((0, 400), (50, 400), width="7")
    osm.way((50, 400), (100, 400), width="13")
    osm.area(20, 404, 50, 2, **lane)
    query = "select osm_type, osm_id, side, detail from api.tag_issue where code = "
    assert run()(query + "'area_beyond_width'") == [
        (
            "W",
            beyond,
            None,
            f"parking=lane, aber laut width=7.4 neben der Fahrbahn von Way {narrow}",
        )
    ]


SEPARATE_ISSUES = (
    "select osm_id, side, detail like '%Parkplatz%' from api.tag_issue"
    " where code = 'separate_without_area' order by osm_id"
)


def test_separate_side_without_area_is_reported(osm, run):
    """Die Fläche gegenüber liegt im Umkreis, gehört aber zur anderen Seite."""
    street = osm.way((0, 0), (100, 0), width="8", parking__both="separate")
    osm.area(20, 4, 30, 2)
    assert run()(SEPARATE_ISSUES) == [(street, "right", False)]


@pytest.mark.parametrize("tags", [{"access": "private"}, {"taxi": "designated"}])
def test_uncounted_area_explains_separate_side(osm, run, tags):
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(20, 5, 30, 2, **tags)
    assert run()(SEPARATE_ISSUES) == []


@pytest.mark.parametrize("highway", ["residential", "service"])
def test_separate_side_at_parking_lot(osm, run, highway):
    """An der Straße ist die Fläche vielleicht falsch erfasst, an einer Zufahrt ist sie gemeint."""
    street = osm.way((0, 0), (100, 0), **{**SEPARATE, "highway": highway})
    osm.area(20, 6, 30, 20, parking="surface")
    expected = [(street, "left", True)] if highway == "residential" else []
    assert run()(SEPARATE_ISSUES) == expected


@pytest.mark.parametrize(("length", "is_reported"), [(20, False), (80, True)])
def test_separate_side_continues_to_area(osm, run, length, is_reported):
    """Geteilte Straßen: Das Stück bis zur Kreuzung hat oft keine eigene Fläche."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    rest = osm.way((100, 0), (100 + length, 0), **SEPARATE)
    osm.area(10 if is_reported else 40, 5, 30, 2)
    assert run()(SEPARATE_ISSUES) == ([(rest, "left", False)] if is_reported else [])


@pytest.mark.parametrize("y", [-7, 105])
@pytest.mark.parametrize("x", [-20, -40])
def test_area_at_ring_road(osm, run, x, y):
    """Beide Richtungen führen zum selben Way, nur eine davon an der Fläche entlang."""
    ring = {"width": "10", "parking__right": "separate"}
    osm.way((0, 0), (100, 0), (100, 100), (0, 100), **ring)
    osm.way((0, 100), (-100, 100), (-100, 0), (0, 0), **ring)
    osm.area(x, y, 60, 2)
    query = run()
    assert query(SEGMENTS) == [("right", near(60), 11, "estimated")]
    assert query("select st_issimple(geom) from core.segment") == [(True,)]


@pytest.mark.parametrize("is_reversed", [False, True])
@pytest.mark.parametrize("widths", [("6", "14"), ("14", "6")])
def test_different_road_widths_do_not_lengthen_the_area(osm, run, widths, is_reversed):
    """Springt der Bordstein am Übergang zweier Ways, zählt der Versatz nicht als Parklänge."""
    osm.way((0, 0), (50, 0), width=widths[0], parking__right="separate")
    points = [(50, 0), (100, 0)]
    side = "left" if is_reversed else "right"
    osm.way(
        *(reversed(points) if is_reversed else points),
        width=widths[1],
        **{f"parking__{side}": "separate"},
    )
    osm.area(25, -8, 48, 2)
    query = run()
    assert query("select length_m, st_npoints(st_simplify(geom, 1e-6)) from api.segment") == [
        (pytest.approx(48, abs=0.1), 2)
    ]


@pytest.mark.parametrize("x", [40, 60])
def test_crossing_divides_area_beside_both_ways(osm, run, x):
    osm.way((0, 0), (40, 0), (50, 0), width="6", parking__right="separate")
    osm.way((50, 0), (60, 0), (100, 0), width="14", parking__right="separate")
    osm.area(25, -8, 48, 2)
    osm.node((x, 0), highway="crossing", crossing="zebra")
    assert run()("select sum(length_m), count(*) from api.segment") == [
        (pytest.approx(39, abs=0.1), 2)
    ]


@pytest.mark.parametrize("is_point", [False, True])
def test_area_belongs_to_the_carriageway_beside_it(osm, run, is_point):
    """Der breit angenommene Bordstein der Gegenfahrbahn reicht über die eigene hinaus."""
    near = osm.way((100, 0), (0, 0), name="Oranienstraße", oneway="yes")
    osm.way((0, -5), (100, -5), name="Oranienstraße", oneway="yes", width="19")
    if is_point:
        tags = {"amenity": "parking_space", "parking": "lane", "orientation": "parallel"}
        osm.node((50, 4.5), **tags)
    else:
        osm.area(40, 3.5, 20, 2, parking="lane")
    assert run()("select way_id, side from api.segment") == [(near, "right")]


BEND = [(0, 0), (84, 0), (100, 5), (200, 5)]
HEIGHTS = """
    select length_m, capacity, st_npoints(s.geom),
        st_y(st_startpoint(m.geom)) - st_y(o.geom), st_y(st_endpoint(m.geom)) - st_y(o.geom)
    from api.segment as s
    cross join lateral (select st_transform(s.geom, 25833) as geom) as m
    cross join (
        select st_startpoint(st_transform(geom, 25833)) as geom
        from osm.road order by way_id limit 1
    ) as o"""


def bent_street(osm):
    """Kurz vor dem nächsten Knoten knickt die OSM-Linie ab, die Straße nicht."""
    for start, end in pairwise(BEND):
        osm.way(start, end, width="10", parking__right="separate")


@pytest.mark.parametrize(
    ("x", "length", "capacity"),
    [(76, 16, 6), (90, 2.5, 1)],
)
def test_straight_area_keeps_its_direction(osm, run, x, length, capacity):
    """Sebastianstraße in Berlin: Die Buchten sind gerade, die OSM-Linie knickt daneben ab."""
    bent_street(osm)
    osm.area(x, -9, length, 4.6, orientation="perpendicular")
    ((found, vehicles, points, start, end),) = run()(HEIGHTS)
    assert (found, vehicles, points) == (near(length), capacity, 2)
    assert start == pytest.approx(end, abs=0.05)


def test_bent_area_follows_the_kerb(osm, run):
    bent_street(osm)
    osm.polygon(
        (74, -5), (84, -5), (95, -1.6), (94, -6.2), (84, -9.6), (74, -9.6),
        orientation="perpendicular",
    )  # fmt: skip
    ((_, _, points, start, end),) = run()(HEIGHTS)
    assert points > 2
    assert end - start > 2


def test_crossing_divides_a_turned_area(osm, run):
    """Der Streifen liegt neben dem Bordstein, auf dem die Querung gesucht wird."""
    osm.way((0, 0), (84, 0), width="10", parking__right="separate")
    osm.way((84, 0), (92, 2.5), (100, 5), width="10", parking__right="separate")
    osm.node((92, 2.5), highway="crossing", crossing="marked")
    osm.area(70, -9, 30, 4.6, orientation="perpendicular")
    assert len(run()(HEIGHTS)) == 2
