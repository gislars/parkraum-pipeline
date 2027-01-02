"""Separat erfasste Parkflächen. Die Straße ist 10 m breit, der Bordstein liegt bei y = ±5."""

from itertools import pairwise
from math import cos, radians, sin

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
    """Der Streifen läuft als eine Linie über alle Ways, auch wenn einer umgedreht ist (#48)."""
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
    """Jede Fläche bekommt nur ihren eigenen Streifen, nicht die Länge beider."""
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


DRIVEWAY = {"highway": "service", "width": "6"}


@pytest.mark.parametrize("tags", [{}, {"service": "driveway"}, {"service": "parking_aisle"}])
def test_area_at_a_driveway_counts(osm, run, tags):
    """Zufahrten ohne Parktags stehen nicht in api.kerb_line, die Fläche zählt trotzdem."""
    driveway = osm.way((0, 0), (100, 0), **DRIVEWAY, **tags)
    area = osm.area(20, 3, 30, 2)
    query = run()
    assert query(SEGMENTS) == [("left", near(30), 5, "estimated")]
    assert query("select way_id, area_id from api.segment") == [(driveway, area)]
    assert query("select count(*) from api.kerb_line") == [(0,)]
    assert query("select count(*) from api.tag_issue") == [(0,)]


def test_area_at_a_split_driveway_is_one_strip(osm, run):
    osm.way((0, 0), (40, 0), **DRIVEWAY)
    osm.way((40, 0), (100, 0), **DRIVEWAY)
    osm.area(20, 3, 40, 2)
    assert run()(SEGMENTS) == [("left", near(40), 7, "estimated")]


def test_area_prefers_the_street_over_a_closer_driveway(osm, run):
    street = osm.way((0, 0), (100, 0), **SEPARATE)
    osm.way((0, 13), (100, 13), **DRIVEWAY)
    osm.area(20, 8, 30, 2)
    assert run()("select way_id, length_m from api.segment") == [(street, near(30))]


def test_driveway_next_to_an_area_does_not_continue_the_street(osm, run):
    """Der Streifen der Straße endet am Übergang, auch wenn die Zufahrt eine Hilfslinie bekommt."""
    osm.way((0, 0), (50, 0), width="6", parking__left="lane", parking__left__orientation="parallel")
    osm.way((50, 0), (150, 0), **DRIVEWAY)
    osm.area(80, 3, 30, 2)
    rows = run()("select area_id is null, length_m from api.segment order by 1")
    assert rows == [(False, near(30)), (True, near(50))]


def test_area_on_a_parking_lot_is_counted_there(osm, run):
    osm.way((0, 0), (100, 0), **DRIVEWAY, service="parking_aisle")
    osm.area(20, 3, 30, 2)
    osm.area(10, -10, 80, 20, parking="surface")
    query = run()
    assert query(SEGMENTS) == []
    assert query("select count(*) from api.tag_issue") == [(0,)]


def test_strip_on_the_edge_of_a_driveway(osm, run):
    """Wie in Lübeck (Way 131388670): Die Fläche umschließt einen Ring aus zwei Zufahrten.

    Frei bleibt nur die Einmündung, egal wie der Ring gedreht ist.
    """
    service = {"highway": "service"}
    for number in range(12):
        x, y, angle = 100 * (number % 4), 100 * (number // 4), radians(15 * number + 3)

        def turned(*points, x=x, y=y, angle=angle):
            return [
                (x + e * cos(angle) - n * sin(angle), y + e * sin(angle) + n * cos(angle))
                for e, n in points
            ]

        start, end = turned((-7.44, -6.59), (-7.43, 12.36))
        osm.way(start, *turned((8.4, -12.03), (14.03, 5.17)), end, **service)
        osm.way(end, *turned((-12.52, -5.03)), start, **service)
        osm.way(*turned((-40.43, -8.07), (-9.96, -17.19), (-9.04, -14.54)), start, **service)
        osm.way(end, *turned((-15.35, 15.02), (-31.71, 20.49)), **service)
        corners = (-21.75, -4.32), (-7.36, -14.85), (9.06, -20.48), (22.37, 4.95), (-14.44, 17.02)
        osm.polygon(*turned(*corners))
    lengths = run()("select sum(length_m) from api.segment group by area_id")
    assert lengths == [(pytest.approx(64.5, abs=1),)] * 12


def test_driveway_with_an_area_leaves_the_street_alone(osm, run):
    """Die Hilfslinie an der Zufahrt nimmt der Straße weder Ladesäulen noch Parkflächen weg."""
    lane = {"parking__left": "lane", "parking__left__orientation": "parallel"}
    street = osm.way((0, 0), (100, 0), width="10", name="A-Straße", **lane)
    driveway = osm.way((0, 12), (100, 12), **DRIVEWAY, name="B-Weg")
    at_street = osm.area(70, 5, 20, 2, **{"street:name": "B-Weg"})
    at_driveway = osm.area(10, 21, 30, 2)
    osm.node((50, 8), amenity="charging_station", capacity="2")
    query = run()
    areas = "select way_id, area_id from api.segment where area_id is not null order by area_id"
    assert query(areas) == [
        (street, at_street),
        (driveway, at_driveway),
    ]
    reserved = "select sum(capacity) from api.segment where 'charging' = any(restrictions)"
    assert query(reserved) == [(2,)]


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


@pytest.mark.parametrize(
    ("size", "tags", "detail"),
    [
        # Oschatzer Ring in Berlin
        ((20, 4), {"orientation": "perpendicular", "capacity": "18"}, ("18", "20", "quer", "44")),
        # Blochmannstraße: Die Plätze liegen wohl quer.
        ((18, 5), {"capacity": "7"}, ("7", "18", "längs", "36")),
        ((18, 5), {"orientation": "perpendicular", "capacity": "7"}, None),
        # Eng, aber mit kleinen Autos möglich
        ((18, 2), {"capacity": "4"}, None),
        # Zwei Reihen hintereinander
        ((20, 11), {"orientation": "perpendicular", "capacity": "16"}, None),
        ((20, 9), {"orientation": "diagonal", "capacity": "14", "location": "median"}, None),
        # Mansteinstraße: Motorräder brauchen weniger Platz.
        (
            (6, 3),
            {
                "orientation": "perpendicular",
                "capacity": "4",
                "access": "no",
                "motorcycle": "designated",
            },
            None,
        ),
        # Eine kurz gezeichnete Fläche für ein Auto sagt nichts über die Anzahl.
        ((2.5, 2), {"capacity": "1"}, None),
    ],
)
def test_capacity_beyond_the_area_is_reported(osm, run, size, tags, detail):
    osm.way((0, 0), (100, 0), parking__both="separate", width="8")
    osm.area(20, 5, *size, **tags)
    query = "select detail from api.tag_issue where code = 'capacity_beyond_length'"
    if detail:
        number, found, sides, needed = detail
        text = (
            f"capacity={number} passt nicht auf {found} m Länge,"
            f" {sides} geparkt braucht das etwa {needed} m"
        )
    assert run()(query) == ([(text,)] if detail else [])


def test_capacity_is_compared_with_the_area_itself(osm, run):
    """Stockholmer Straße in Berlin: Nur ein Stück der eckigen Fläche liegt am Bordstein."""
    osm.way((0, 0), (0, 50), parking__both="separate", width="8")
    corners = (5, 20), (25, 20), (25, 40), (20, 40), (20, 25), (5, 25)
    osm.polygon(*corners, orientation="perpendicular", capacity="13")
    query = run()
    assert query("select capacity from api.segment where length_m < 21") == [(13,)]
    assert query("select code from api.tag_issue where code like 'capacity%'") == []


def test_area_is_on_the_carriageway_around_the_line(osm, run):
    """Diesterwegstraße in Berlin: Der Way liegt mitten auf der Fahrbahn statt in der Fahrgasse."""
    tags = {
        "parking__left": "separate",
        "parking__right": "lane",
        "parking__right__orientation": "perpendicular",
    }
    osm.way((0, 0), (100, 0), width="11", **tags)
    osm.area(20, 3.8, 30, 1.5, parking="lane")
    # Hier ist die Breite zu klein, auch von der Mitte aus gemessen.
    osm.way((0, 200), (100, 200), width="8", **tags)
    beyond = osm.area(20, 203.8, 30, 1.5, parking="lane")
    query = "select osm_id from api.tag_issue where code = 'area_beyond_width'"
    assert run()(query) == [(beyond,)]


def test_capacity_beyond_the_side_is_reported(osm, run):
    """Freigehaltene Stellen zählen dabei nicht: Dort sagt die Anzahl nichts über den Tag."""
    lane = {"parking__left": "lane", "parking__left__orientation": "perpendicular"}
    osm.way((0, 0), (20, 0), **lane, parking__left__capacity="18")
    osm.way((0, 200), (30, 200), **lane, parking__left__capacity="11")
    osm.node((30, 200), highway="turning_circle")
    query = "select side, detail from api.tag_issue where code = 'capacity_beyond_length'"
    text = "capacity=18 passt nicht auf 20 m Länge, quer geparkt braucht das etwa 44 m"
    assert run()(query) == [("left", text)]


def test_width_says_nothing_beside_the_normal_carriageway(osm, run):
    """Nur die erste Fläche liegt längs neben der Straße, zu der `width` gehört."""
    lane = {"parking": "lane"}
    for y in (0, 200, 400, 600, 800):
        osm.way((0, y), (100, y), width="6", parking__both="separate")
    reported = osm.area(20, 5, 30, 2, **lane)
    # Wendeplatz am Ende
    osm.node((100, 200), highway="turning_circle")
    osm.area(80, 205, 15, 2, **lane)
    # Schräg über der Ecke einer Kreuzung
    osm.way((0, 400), (0, 500), width="6")
    osm.polygon((4, 408), (8, 404), (9.4, 405.4), (5.4, 409.4), **lane)
    # Näher an einer Zufahrt daneben, die andere Zufahrt quert nur
    osm.way((0, 609), (100, 609), highway="service")
    osm.area(20, 605, 30, 2, **lane)
    osm.way((35, 800), (35, 850), highway="service")
    crossed = osm.area(20, 805, 30, 2, **lane)
    query = "select osm_id from api.tag_issue where code = 'area_beyond_width' order by osm_id"
    assert run()(query) == [(reported,), (crossed,)]


ACROSS = {"orientation": "perpendicular"}


@pytest.mark.parametrize(
    ("x", "size", "tags", "length", "capacity"),
    [
        # Schönstraße in Berlin: Die Fläche liegt quer zur Straße.
        (6, (30, 5), ACROSS, 30, 12),
        (-36, (30, 5), ACROSS, 30, 12),
        (6, (30, 5), {**ACROSS, "capacity": "14"}, 30, 14),
        (6, (21, 2), {}, 21, 4),
        # Ein einzelner Stellplatz ist nur tief, auch ein breiter.
        (6, (5, 2.5), ACROSS, 2.5, 1),
        (6, (6.4, 3.6), ACROSS, 3.6, 1),
        # Zwei Reihen oder ein Platz mit Fahrweg
        (6, (30, 12), ACROSS, 12, 5),
    ],
)
def test_area_across_the_street_keeps_its_length(osm, run, x, size, tags, length, capacity):  # noqa: PLR0913, PLR0917
    osm.way((0, 0), (0, 100), width="10", parking__both="separate")
    osm.area(x, 40, *size, **tags)
    query = run()
    assert query("select length_m, capacity from api.segment") == [(near(length), capacity)]
    assert query("select count(*) from api.space") == [(capacity,)]


def test_street_bending_around_an_area(osm, run):
    """Way 1395554415 in Berlin: Der Streifen folgt der Fläche und nicht der Straße um sie herum."""
    osm.way((0, 0), (40, 0), (40, 16), (0, 16), width="6", parking__both="separate")
    osm.area(28, 5, 6, 4.6, orientation="perpendicular")
    assert run()("select length_m, capacity from api.segment") == [(near(6), 2)]


@pytest.mark.parametrize(("start", "length"), [(90, 40), (70, 30)])
def test_area_beyond_the_end_of_the_street(osm, run, start, length):
    """Hendrichplatz in Berlin: Die Straße endet, die Fläche nicht. Ein kurzer Rest zählt nicht."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(start, 5, 40, 2)
    assert run()("select length_m from api.segment") == [(near(length),)]


def test_overhang_of_a_diagonal_area_counts_once(osm, run):
    """Die eigene Länge reicht schon von der vordersten bis zur hintersten Ecke."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.polygon((90, 5), (120, 5), (123.3, 9.5), (93.3, 9.5), orientation="diagonal")
    assert run()("select length_m, capacity from api.segment") == [(near(33.3), 10)]


def test_street_at_the_end_does_not_cut_the_area(osm, run):
    """Querung und Bordstein der Straße liegen neben der Schmalseite, nicht an den Stellplätzen."""
    osm.way((0, 0), (0, 42), (0, 100), width="10", parking__both="separate")
    osm.node((0, 42), highway="crossing", crossing="zebra")
    osm.area(7, 40, 30, 5, orientation="perpendicular")
    query = run()
    assert query("select length_m, capacity from api.segment") == [(near(30), 12)]
    # Die Fläche liegt wie am Bordstein auf der Außenseite, dort steht auch die Beschriftung.
    assert query(
        "select st_intersects(st_transform(a.geom, 4326), s.label_geom)"
        " from core.segment as s cross join osm.parking_area as a"
    ) == [(True,)]


@pytest.mark.parametrize(("side", "is_reported"), [("separate", False), ("no", True), (None, True)])
def test_area_at_unrated_way_is_not_reported(osm, run, side, is_reported):
    """Ein Feldweg wird nicht ausgewertet, seine Parkfläche ist trotzdem richtig erfasst."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.way((0, 60), (100, 60), highway="track", **({"parking__left": side} if side else {}))
    osm.area(20, 63, 30, 2)
    query = run()
    assert query(SEGMENTS) == []
    codes = query("select code from api.tag_issue where osm_id is not null and side is null")
    assert codes == ([("area_without_road",)] if is_reported else [])


@pytest.mark.parametrize(
    ("case", "is_assigned"),
    [
        (("separate", 12, None), True),  # Brauereihof
        (("separate", 21, None), False),
        (("no", 12, None), False),
        (("separate", 12, "track"), False),
    ],
)
def test_farther_kerb_needs_separate(osm, run, case, is_assigned):
    status, distance, other = case
    osm.way((0, 0), (100, 0), width="10", parking__left=status)
    osm.area(20, 5 + distance, 30, 2)
    if other:
        osm.way((0, 12 + distance), (100, 12 + distance), highway=other, parking__right="separate")
    query = run()
    spaces = query("select capacity from api.segment")
    assert spaces == ([(5,)] if is_assigned else [])
    codes = {code for (code,) in query("select code from api.tag_issue")}
    if is_assigned:
        assert codes == set()
    else:
        assert ("area_without_road" in codes) == (other is None)


def test_farther_kerb_is_not_used_at_a_driveway(osm, run):
    osm.way((0, 0), (100, 0), **SEPARATE)
    driveway = osm.way((0, 22), (100, 22), highway="service")
    osm.area(20, 17, 30, 2)
    assert run()("select way_id from api.segment") == [(driveway,)]


@pytest.mark.parametrize("tags", [{"level": "-1"}, {"location": "underground"}])
def test_underground_area_is_not_at_the_street(osm, run, tags):
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(20, 5, 30, 2, orientation=None, **tags)
    query = run()
    assert query(SEGMENTS) == []
    assert query("select code from api.tag_issue") == [("separate_without_area",)]


def test_area_in_an_underpass_counts(osm, run):
    osm.way((0, 0), (100, 0), layer="-1", **SEPARATE)
    osm.area(20, 5, 30, 2, layer="-1")
    assert run()(SEGMENTS) == [("left", near(30), 5, "estimated")]


SEPARATE_ISSUES = (
    "select osm_id, side from api.tag_issue where code = 'separate_without_area' order by osm_id"
)


def test_separate_side_without_area_is_reported(osm, run):
    """Die Fläche gegenüber liegt im Umkreis, gehört aber zur anderen Seite."""
    street = osm.way((0, 0), (100, 0), width="8", parking__both="separate")
    osm.area(20, 4, 30, 2)
    empty = osm.way((0, 200), (100, 200), width="8", parking__right="separate")
    query = run()
    assert query(SEPARATE_ISSUES) == [(street, "right"), (empty, "right")]
    assert query("select detail from api.tag_issue order by osm_id") == [
        ("parking=separate steht für beide Seiten, eine Parkfläche ist aber nur links erfasst",),
        ("für die rechte Seite steht parking=separate, dort ist aber keine Parkfläche erfasst",),
    ]


@pytest.mark.parametrize("tags", [{"access": "private"}, {"taxi": "designated"}])
def test_uncounted_area_explains_separate_side(osm, run, tags):
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(20, 5, 30, 2, **tags)
    assert run()(SEPARATE_ISSUES) == []


def test_area_at_the_next_way_is_not_on_the_facing_side(osm, run):
    """Fanningerstraße: Die Fläche liegt im Umkreis, aber neben dem Way davor."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(60, 5, 38, 2)
    street = osm.way((100, 0), (150, 0), width="10", parking__both="separate")
    query = run()
    assert query(SEPARATE_ISSUES) == [(street, "right")]
    assert query("select detail from api.tag_issue") == [
        ("für die rechte Seite steht parking=separate, dort ist aber keine Parkfläche erfasst",)
    ]


@pytest.mark.parametrize(("length", "is_reported"), [(15, False), (25, True)])
def test_short_side_needs_no_area(osm, run, length, is_reported):
    """Auf dem kurzen Stück an einer Kreuzung ist kein Platz zum Parken."""
    street = osm.way((0, 0), (length, 0), **SEPARATE)
    osm.way((0, -50), (0, 50), width="8")
    assert run()(SEPARATE_ISSUES) == ([(street, "left")] if is_reported else [])


A_STREET = {"name": "A-Straße", "width": "10"}
B_STREET = {"name": "B-Straße", "width": "10"}
NAME_ISSUES = "select osm_id, detail from api.tag_issue where code = 'street_name_mismatch'"


@pytest.mark.parametrize(
    ("sides", "name", "expected"),
    [
        (("no", "separate"), "B-Straße", "B-Straße"),  # Brauereihof, Kissingenplatz
        (("no", "separate"), None, "B-Straße"),
        (("no", "separate"), "A-Straße", "A-Straße"),
        (("separate", "separate"), "B-Straße", "B-Straße"),
        (("separate", "separate"), None, "A-Straße"),
    ],
)
def test_name_and_tags_decide_between_close_streets(osm, run, sides, name, expected):
    """Der Bordstein von A ist 3,2 m entfernt, der von B 3,8 m."""
    osm.way((0, 0), (100, 0), parking__left=sides[0], **A_STREET)
    osm.way((0, 17), (100, 17), parking__right=sides[1], **B_STREET)
    osm.area(20, 7.2, 30, 2, **{"street:name": name})
    query = run()
    assert query("select name, capacity from api.segment") == [(expected, 5)]
    assert query(NAME_ISSUES) == []


@pytest.mark.parametrize(
    ("side_a", "side_b", "expected"),
    [
        ("no", "separate", "B-Straße"),  # Maximiliankorso
        ("separate", "separate", "A-Straße"),  # Johannes-Tobei-Straße
        ("separate", "no", "A-Straße"),
    ],
)
def test_farther_street_needs_name_and_tags(osm, run, side_a, side_b, expected):
    """Der Streifen bleibt am nächsten Bordstein, nur die Straße wechselt."""
    osm.way((0, 0), (100, 0), parking__left=side_a, **A_STREET)
    osm.way((0, 25), (100, 25), parking__right=side_b, **B_STREET)
    area = osm.area(20, 5, 30, 2, **{"street:name": "B-Straße"})
    query = run()
    assert query("select name, capacity from api.segment") == [(expected, 5)]
    assert query(
        "select round(st_distance(s.geom::geography, k.geom::geography)) from api.segment as s"
        " cross join api.kerb_line as k where k.name = 'A-Straße' and k.side = 'left'"
    ) == [(0,)]
    text = "laut street:name gehört die Fläche zu „B-Straße“, daneben liegt aber „A-Straße“"
    assert query(NAME_ISSUES) == ([(area, text)] if expected == "A-Straße" else [])


def test_other_street_does_not_cost_spaces(osm, run):
    """Die andere Straße endet vor der Fläche, neben ihr hat sie keinen Bordstein."""
    osm.way((0, 0), (100, 0), parking__left="no", **A_STREET)
    osm.way((35, 100), (35, 11), parking__both="separate", **B_STREET)
    osm.area(20, 6, 30, 5, orientation="perpendicular", **{"street:name": "B-Straße"})
    assert run()("select name, sum(capacity) from api.segment group by name") == [("B-Straße", 12)]


@pytest.mark.parametrize(
    ("road", "is_reported"),
    [("A-Straße", True), ("Seidelstraße", False), (None, False)],  # ohne Namen: Venusstraße
)
def test_wrong_street_name_is_reported(osm, run, road, is_reported):
    osm.way((0, 0), (100, 0), **SEPARATE, **({"name": road} if road else {}))
    area = osm.area(20, 5, 30, 2, **{"street:name": "Seidelstraße"})
    text = "laut street:name gehört die Fläche zu „Seidelstraße“, daneben liegt aber „A-Straße“"
    assert run()(NAME_ISSUES) == ([(area, text)] if is_reported else [])


def test_only_counted_areas_are_reported(osm, run):
    """Zählt eine Fläche nicht mit, hilft auch eine erfasste Ausrichtung nicht."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.way((0, 100), (100, 100), highway="service")
    counted = osm.area(5, 5, 20, 2, orientation=None, access="permissive")
    osm.area(35, 5, 20, 2, orientation=None, access="private")
    osm.area(65, 5, 20, 2, orientation="unknown", access="private")
    at_driveway = osm.area(5, 103, 20, 2, orientation=None)
    osm.area(0, 300, 20, 2, access="private")
    assert run()("select osm_id, code from api.tag_issue order by osm_id") == [
        (counted, "orientation_assumed"),
        (at_driveway, "orientation_assumed"),
    ]


@pytest.mark.parametrize(
    ("depth", "tags", "expected"),
    [
        (4.6, {}, ("area_too_deep", "orientation=parallel, die Fläche ist aber 4,6 m tief")),
        (3.8, {}, None),  # breite Längsparkplätze gibt es oft
        (4.6, {"capacity": "4"}, None),  # gezählt wird die Anzahl, nicht die Ausrichtung
        (4.6, {"est_capacity": "4"}, None),
        (4.6, {"location": "median"}, None),  # zwei Reihen längs nebeneinander
        (4.6, {"access": "no", "hgv": "designated"}, None),  # Lastwagen sind breiter
        (
            3.8,
            {"orientation": None},
            (
                "orientation_assumed",
                "orientation fehlt, gerechnet wird mit perpendicular. Die Fläche ist 3,8 m tief, "
                "das spricht für quer oder schräg",
            ),
        ),
        (
            2,
            {"orientation": None},
            ("orientation_assumed", "orientation fehlt, parallel angenommen"),
        ),
    ],
)
def test_deep_area_is_probably_not_parallel(osm, run, depth, tags, expected):
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(20, 5, 20, depth, **tags)
    issues = "select code, detail from api.tag_issue where code in "
    issues += "('area_too_deep', 'orientation_assumed')"
    assert run()(issues) == ([expected] if expected else [])


@pytest.mark.parametrize(
    ("length", "depth", "tags", "is_reported"),
    [
        (5.2, 4.3, {}, True),  # quer passen zwei Autos hin
        (4.6, 4.3, {}, False),  # auch quer nur eines
        (5.2, 4.3, {"disabled": "designated", "access": "no"}, False),  # breitere Plätze
    ],
)
def test_short_deep_area_is_reported(  # noqa: PLR0913, PLR0917 - Fixtures
    osm, run, length, depth, tags, is_reported
):
    """Auch eine kurze Fläche ist falsch erfasst, wenn dort zwei Autos quer stehen können."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(20, 5, length, depth, **tags)
    query = run()
    assert query("select count(*) from api.tag_issue where code = 'area_too_deep'") == [
        (int(is_reported),)
    ]
    # Ein falsches Tag wird nur gemeldet, nicht ausgeglichen.
    assert query("select orientation, sum(capacity) from api.segment group by 1") == [
        ("parallel", 1)
    ]


DIAGONAL = {"parking__left": "street_side", "parking__left__orientation": "diagonal"}
PARALLEL = {"parking__left": "street_side", "parking__left__orientation": "parallel"}
ON_LANE = {"parking__left": "lane", "parking__left__orientation": "parallel"}


@pytest.mark.parametrize(
    ("depth", "street", "tags", "expected", "hint"),
    [
        (5, {"parking__left": "separate"}, {}, ("perpendicular", 8), "das spricht für quer"),
        (2, {"parking__left": "separate"}, {}, ("parallel", 4), "parallel angenommen"),
        (5, DIAGONAL, {}, ("diagonal", 6), "Am Way ist links diagonal eingetragen"),
        (5, PARALLEL, {}, ("parallel", 4), "das ist viel fürs Längsparken. Am Way ist links"),
        # Auf der Fahrbahn stehen sie längs, in der Bucht daneben nicht.
        (5, ON_LANE, {}, ("perpendicular", 8), "das spricht für quer"),
        # Fehlt die Angabe auch am Way, ist sein parallel selbst nur angenommen.
        (5, {"parking__left": "street_side"}, {}, ("perpendicular", 8), "das spricht für quer"),
        # Unbrauchbar am Way: Der Hinweis darf nicht behaupten, dort stünde quer.
        (
            5,
            {**PARALLEL, "parking__left__orientation": "no"},
            {},
            ("perpendicular", 8),
            "m tief, das spricht für quer oder schräg",
        ),
        # Flach genug fürs Längsparken: Die Angabe am Way passt nicht zur Fläche.
        (2, DIAGONAL, {}, ("parallel", 4), "parallel angenommen"),
        (5, {"parking__left": "separate"}, {"location": "median"}, ("parallel", 4), "parallel an"),
        # Die Angabe an der Fläche hat Vorrang.
        (5, DIAGONAL, {"orientation": "perpendicular"}, ("perpendicular", 8), None),
    ],
)
def test_missing_orientation_follows_depth_and_street(  # noqa: PLR0913, PLR0917 - Fixtures
    osm, run, depth, street, tags, expected, hint
):
    """Fehlt orientation, zählt ab 3,5 m Tiefe die Angabe am Way, sonst Querparken (ADR 0043)."""
    osm.way((0, 0), (100, 0), width="10", **street)
    area = osm.area(20, 5, 20, depth, **{"orientation": None, **tags})
    query = run()
    found = f"select orientation, sum(capacity) from api.segment where area_id = {area} group by 1"
    assert query(found) == [expected]
    hints = f"select detail from api.tag_issue where osm_type = 'W' and osm_id = {area}"
    details = [detail for (detail,) in query(hints)]
    assert len(details) == (hint is not None)
    assert all(hint in detail for detail in details)


def test_area_inside_another_is_reported(osm, run):
    """Ein Hinweis je Stelle, an der größeren Fläche. Gezählt wird jede Stelle einmal."""
    osm.way((0, 0), (200, 0), **SEPARATE)
    outer = osm.area(10, 5, 50, 2)
    inner = [osm.area(x, 5, 11, 2) for x in (10, 22, 34, 46)]
    same = [osm.area(80, 5, 20, 2) for _ in range(2)]
    query = run()
    found = "select osm_id, detail from api.tag_issue where code = 'area_duplicated' order by 1"
    assert query(found) == [
        (outer, f"darin liegen 4 weitere: {', '.join(f'Way {i}' for i in inner[:3])} und 1 mehr"),
        (same[1], f"darin liegt eine weitere: Way {same[0]}"),
    ]
    assert query("select count(*) from api.parking_area where capacity > 0") == [(5,)]


COUNTED = "select area_id, capacity from api.segment where capacity > 0 order by 1"


@pytest.mark.parametrize("amenity", ["parking", "parking_space"])
def test_parts_count_instead_of_the_whole(osm, run, amenity):
    """Einzelne Stellflächen gehen der gemeinsamen Fläche vor, auch wenn diese jünger ist."""
    osm.way((0, 0), (200, 0), **SEPARATE)
    parts = [osm.area(x, 5, 11, 2, amenity=amenity, orientation="parallel") for x in (10, 22, 34)]
    osm.area(10, 5, 35, 2, capacity="9", orientation="parallel")
    query = run()
    assert query(COUNTED) == [(part, 2) for part in parts]
    issues = [("area_duplicated",)] if amenity == "parking" else []
    assert query("select code from api.tag_issue") == issues


@pytest.mark.parametrize("is_larger", [False, True])
def test_newer_of_two_equal_areas_counts(osm, run, is_larger):
    osm.way((0, 0), (200, 0), **SEPARATE)
    osm.area(10, 5, 30, 2, capacity="9", orientation="parallel")
    newer = osm.area(10, 5, *((31, 2.1) if is_larger else (29, 1.9)), orientation="parallel")
    assert [area for area, _ in run()(COUNTED)] == [newer]


@pytest.mark.parametrize("amenity", ["parking", "parking_space"])
def test_few_parts_do_not_replace_the_whole(osm, run, amenity):
    osm.way((0, 0), (200, 0), **SEPARATE)
    whole = osm.area(10, 5, 60, 2, capacity="11", orientation="parallel")
    osm.area(20, 5, 6, 2, amenity=amenity, orientation="parallel", disabled="designated")
    assert run()(COUNTED) == [(whole, 11)]


def test_private_part_does_not_replace_the_whole(osm, run):
    osm.way((0, 0), (200, 0), **SEPARATE)
    whole = osm.area(10, 5, 30, 2, orientation="parallel")
    osm.area(10, 5, 30, 2, orientation="parallel", access="private")
    assert run()(COUNTED) == [(whole, 5)]


def test_obstacle_counts_in_the_area_that_counts(osm, run):
    osm.way((0, 0), (200, 0), **SEPARATE)
    osm.area(10, 5, 30, 2, orientation="parallel")
    osm.area(10, 5, 30, 2, orientation="parallel")
    osm.node((25, 6), natural="tree", **{"obstacle:parking": "yes"})
    assert run()("select reason from api.cutout where reason = 'obstacle'") == [("obstacle",)]


@pytest.mark.parametrize(
    ("x", "tags"),
    [(30, {}), (22, {}), (10, {"access": "private"})],
    ids=["daneben", "nur zum Teil", "zählt nicht mit"],
)
def test_neighbouring_areas_are_not_reported(osm, run, x, tags):
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.area(10, 5, 20, 2)
    osm.area(x, 5, 18, 2, **tags)
    assert run()("select code from api.tag_issue") == []


@pytest.mark.parametrize("highway", ["residential", "service"])
def test_separate_side_at_parking_lot(osm, run, highway):
    """Der Parkplatz ist gemeint, an einer Straße aber nur auf seiner Seite."""
    osm.way((0, 0), (100, 0), **{**SEPARATE, "highway": highway})
    both = osm.way((0, 200), (100, 200), width="6", highway=highway, parking__both="separate")
    osm.area(20, 6, 30, 20, parking="surface")
    osm.area(20, 204, 30, 20, parking="surface")
    expected = [(both, "right")] if highway == "residential" else []
    assert run()(SEPARATE_ISSUES) == expected


@pytest.mark.parametrize(("length", "is_reported"), [(20, False), (80, True)])
def test_separate_side_continues_to_area(osm, run, length, is_reported):
    """Geteilte Straßen: Das Stück bis zur Kreuzung hat oft keine eigene Fläche."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    rest = osm.way((100, 0), (100 + length, 0), **SEPARATE)
    osm.area(10 if is_reported else 40, 5, 30, 2)
    assert run()(SEPARATE_ISSUES) == ([(rest, "left")] if is_reported else [])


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


@pytest.mark.parametrize("crossing_has_parking", [False, True])
def test_area_belongs_to_the_street_along_its_long_side(osm, run, crossing_has_parking):
    """Parkinsel Gatower Straße in Berlin (Way 35269674): Ein Weg quert sie genau in der Mitte."""
    south = osm.way((0, -7), (50, -7), (100, -7), width="4", parking__left="separate")
    north = osm.way((100, 7), (50, 7), (0, 7), width="4", parking__left="separate")
    tags = {"parking__both": "separate"} if crossing_has_parking else {}
    crossing = osm.way((50, -7), (50, 7), highway="service", width="4", **tags)
    osm.area(5, -4.7, 90, 9.4, orientation="perpendicular", location="median")
    ways = {way for (way,) in run()("select way_id from api.segment")}
    assert ways == ({crossing} if crossing_has_parking else {south, north})


@pytest.mark.parametrize(
    ("side", "length", "moves"), [("right", 20, True), ("left", 20, False), ("right", 5, False)]
)
def test_area_only_moves_to_the_side_facing_it(osm, run, side, length, moves):
    """Kleine Flächen bleiben: Ihre lange Seite ist womöglich die Tiefe zweier Stellplätze."""
    tags = {f"parking__{side}": "separate"}
    beside = osm.way((-50, 0), (50, 0), width="4", **tags)
    across = osm.way((0, -30), (0, -1), highway="residential", width="4")
    osm.area(-length / 2, -8, length, 4.9, orientation="perpendicular")
    assert run()("select distinct way_id from api.segment") == [(beside if moves else across,)]


def test_street_around_a_deep_island_does_not_turn_its_strip(osm, run):
    """Parkinsel Eisackstraße in Berlin (Way 154384097): Eine Straße führt als U um sie herum."""
    osm.way((0, 0), (40, 0), (40, 16), (0, 16), width="4", parking__left="separate")
    rounded = (2, 3), (33, 3), (36, 6), (36, 10), (33, 13), (2, 13)
    osm.polygon(*rounded, orientation="diagonal", location="median", est_capacity="18")
    query = "select sum(capacity), max(st_length(geom::geography)) from api.segment"
    ((capacity, length_m),) = run()(query)
    assert capacity == 18
    assert length_m == pytest.approx(34, abs=1)


@pytest.mark.parametrize(
    ("depth", "tags", "rows"),
    [
        (10, {"location": "median", "est_capacity": "19"}, [(2, 10), (14, 9)]),
        (10, {"location": "median"}, [(2, 9), (14, 9)]),
        (7, {"location": "median", "est_capacity": "19"}, [(2, 19)]),  # zu flach für zwei Reihen
    ],
)
def test_one_street_around_an_island_has_two_rows(osm, run, depth, tags, rows):
    """Beide Seiten liegen am selben Bordstein, trotzdem steht an jeder eine Reihe (ADR 0036)."""
    far = depth + 6.4  # die untere Seite liegt näher an der Insel
    osm.way((0, 0), (40, 0), (40, far), (0, far), width="4", parking__left="separate")
    osm.area(2, 3, 31, depth, orientation="diagonal", **tags)
    query = """
        select
            round(st_y(st_centroid(st_transform(s.geom, 25833))) - st_y(o.geom))::integer as y,
            capacity
        from api.segment as s
        cross join (
            select st_startpoint(st_transform(geom, 25833)) as geom from osm.road
        ) as o
        order by y
    """
    assert run()(query) == rows


AROUND = [(0, 0), (40, 0), (40, 16), (0, 16)]


@pytest.mark.parametrize(
    ("road", "area", "lengths"),
    [
        (AROUND, [(2, 3), (23, 3), (33, 13), (12, 13)], [21, 21]),  # schräge Enden
        ([*AROUND[:3], (22, 16)], [(2, 3), (33, 3), (33, 13), (2, 13)], [31, 11]),  # halb umfahren
        ([(14, 0), (40, 0), (40, 13), (14, 13)], [(2, 3), (33, 3), (33, 10), (2, 10)], [19]),
    ],
)
def test_second_row_ends_where_the_street_ends(osm, run, road, area, lengths):
    osm.way(*road, width="4", parking__left="separate")
    osm.polygon(*area, orientation="diagonal", location="median")
    rows = run()("select length_m from api.segment order by length_m desc")
    assert [row[0] for row in rows] == [near(length) for length in lengths]


def test_curved_island_keeps_one_row(osm, run):
    """Eine gebogene Reihe läge gespiegelt falsch herum."""

    def arc(radius, start, end):
        angles = [radians(start + (end - start) * i / 8) for i in range(9)]
        return [(radius * cos(a), radius * sin(a) - 60) for a in angles]

    osm.way(*arc(73, 70, 112), *arc(57, 112, 70), width="4", parking__left="separate")
    osm.polygon(*arc(70, 75, 105), *arc(60, 105, 75), orientation="diagonal", location="median")
    assert run()("select count(*) from api.segment") == [(1,)]


def test_each_of_two_rows_ends_with_its_half_of_the_area(osm, run):
    """Wie am schrägen Ende der Parkinsel Gatower Straße in Berlin (Way 35269674)."""
    south = osm.way((0, -7), (50, -7), (100, -7), width="4", parking__left="separate")
    osm.way((100, 7), (50, 7), (0, 7), width="4", parking__left="separate")
    slanted = (10, -5), (60, -5), (64, 5), (10, 5)
    osm.polygon(*slanted, orientation="perpendicular", location="median")
    rows = run()("select way_id, length_m from api.segment order by length_m")
    assert [length for _, length in rows] == [near(51), near(53)]
    assert rows[0][0] == south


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
    [(76, 16, 7), (90, 2.5, 1)],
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


DIAGONAL = {"orientation": "diagonal"}


def slanted(x, length, y=5, depth=4.5, overhang=3.3):
    """Schrägparkfläche als Parallelogramm, (x, y) ist die Ecke an der Straße."""
    return (x, y), (x + length, y), (x + length + overhang, y + depth), (x + overhang, y + depth)


def test_diagonal_areas_follow_their_edge_at_the_street(osm, run):
    """Wie in der Saltykowstraße in Berlin: Die Streifen beider Flächen überlappten sich."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.polygon(*slanted(20, 22.6), **DIAGONAL)
    osm.polygon(*slanted(42.6, 15), **DIAGONAL)
    query = run()
    assert query(SEGMENTS) == [
        ("left", near(22.6), 7, "estimated"),
        ("left", near(15), 5, "estimated"),
    ]
    overlap = """
        select st_length(st_intersection(a.geom, st_buffer(b.geom, 0.000001))::geography)
        from core.segment as a inner join core.segment as b on a.id < b.id"""
    assert query(overlap) == [(pytest.approx(0, abs=0.3),)]


@pytest.mark.parametrize(
    ("corners", "length", "capacity"),
    [
        # Umriss beginnt mitten auf der Kante, andere Richtung
        (((30, 5), (20, 5), (16.7, 9.5), (39.3, 9.5), (42.6, 5)), 22.6, 7),
        # leicht gebogene Kanten
        (((20, 5), (30, 5.2), (40, 5), (43.3, 9.5), (33.3, 9.7), (23.3, 9.5)), 20, 6),
        (((20, 5), (42.6, 5), (42.6, 9.5), (20, 9.5)), 22.6, 7),
        # Abgeschnittene Ecke, Dreieck und ungleiche Kanten: Der Streifen reicht über die ganze
        # Ausdehnung, die Anzahl folgt aus der Fläche.
        (((20, 5), (40, 5), (43.3, 9.5), (23.3, 9.5), (20, 7)), 23.3, 7),
        (((20, 5), (40, 5), (43.3, 9.5)), 23.3, 3),
        (((20, 5), (30, 5), (43.3, 9.5), (23.3, 9.5)), 23.3, 5),
    ],
)
def test_diagonal_area_shapes(osm, run, corners, length, capacity):
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.polygon(*corners, **DIAGONAL)
    assert run()(SEGMENTS) == [("left", near(length), capacity, "estimated")]


def test_other_areas_keep_their_extent_without_the_corners(osm, run):
    """Beim Querparken zählt die ganze Ausdehnung, nur ohne die spitzen Ecken (ADR 0038)."""
    osm.way((0, 0), (100, 0), **SEPARATE)
    osm.polygon(*slanted(20, 20), orientation="perpendicular")
    assert run()(SEGMENTS) == [("left", near(20.4), 8, "estimated")]


def test_driveway_divides_a_diagonal_area(osm, run):
    osm.way((0, 0), (50, 0), (100, 0), **SEPARATE)
    osm.way((50, 0), (50, 30), highway="service", width="4")
    osm.polygon(*slanted(37, 26), **DIAGONAL)
    # 11 / 3,04 m sind 3,6 je Seite
    assert run()(SEGMENTS) == [("left", near(11), 4, "estimated")] * 2


def test_two_diagonal_rows_on_the_median(osm, run):
    """Jede Reihe folgt der Kante an ihrer Straße."""
    osm.way((0, 0), (100, 0), oneway="yes", **SEPARATE)
    osm.way((100, 19), (0, 19), oneway="yes", **SEPARATE)
    osm.polygon(*slanted(20, 31, depth=9, overhang=6), location="median", **DIAGONAL)
    query = run()
    assert query("select length_m, capacity from api.segment order by id") == [(near(31), 10)] * 2
    starts = "select st_xmin(st_transform(geom, 25833)) from core.segment order by st_ymin(geom)"
    lower, upper = (x for (x,) in query(starts))
    assert upper - lower == near(6)


def test_diagonal_area_beside_a_bend_keeps_its_length(osm, run):
    osm.way((0, 0), (40, 0), (60, 4), **SEPARATE)
    osm.polygon(*slanted(20, 31, y=6), **DIAGONAL)
    assert run()(SEGMENTS) == [("left", near(31), 10, "estimated")]


@pytest.mark.parametrize(("length", "capacity"), [(3.1, 1), (9.3, 3)])
def test_diagonal_area_at_the_end_of_the_street_is_kept(osm, run, length, capacity):
    """Von der Kante liegt nur 1 m am Bordstein, gezählt wird trotzdem die ganze Fläche."""
    osm.way((0, 0), (50, 0), **SEPARATE)
    osm.polygon(*slanted(49, length, overhang=-3.3), **DIAGONAL)
    assert run()(SEGMENTS) == [("left", near(4.3), capacity, "estimated")]


def test_curved_diagonal_area(osm, run):
    """Auch am Bogen ist die Länge Fläche durch Tiefe, gemessen in der Mitte der Fläche."""

    def arc(radius, start, end):
        turns = [radians(start + (end - start) * step / 20) for step in range(21)]
        return [(radius * sin(turn), radius * cos(turn)) for turn in turns]

    osm.way(*arc(60, -60, 60), **SEPARATE)
    osm.polygon(*arc(65, -40, 40), *arc(69.5, 43, -37), **DIAGONAL)
    # 80° bei 67,25 m Radius sind 93,9 m, durch 3,11 m
    assert run()("select capacity from api.segment") == [(30,)]
