"""Einschnitte und spitze Enden eingezeichneter Parkflächen (ADR 0038).

Die Straße ist 10 m breit, der Bordstein liegt bei y = 5.
"""

from math import cos, radians, sin, tan

import pytest

SEPARATE = {"width": "10", "parking__left": "separate"}
CROSSWISE = {"orientation": "perpendicular"}
SEGMENTS = "select length_m, capacity from api.segment order by id"
CUTOUTS = "select kind, count(*) from api.cutout where reason = 'area_shape' group by 1 order by 1"
ISSUES = "select code, detail from api.tag_issue order by code"

# Bogen über 80°, im Uhrzeigersinn: Außen liegt links.
ARC = [(sin(radians(turn)), cos(radians(turn))) for turn in range(-40, 41, 4)]


def near(value):
    return pytest.approx(value, abs=0.15)


def notched(start, end, depth=2, whole=4.5):
    """30 m lange Fläche ab x = 20, die zwischen `start` und `end` nur `depth` tief ist."""
    return (
        (20, 5), (50, 5), (50, 5 + whole), (end, 5 + whole),
        (end, 5 + depth), (start, 5 + depth), (start, 5 + whole), (20, 5 + whole),
    )  # fmt: skip


@pytest.fixture
def street(osm):
    osm.way((0, 0), (100, 0), **SEPARATE)
    return osm


def test_notch_divides_the_area(street, run):
    street.polygon(*notched(33, 36), **CROSSWISE)
    query = run()
    assert query(SEGMENTS) == [(near(13), 5), (near(14), 6)]
    assert query(CUTOUTS) == [("notch", 1)]


def test_notch_at_the_carriageway_counts_too(street, run):
    """Der Baum kann auch zwischen Fahrbahn und Stellplätzen stehen."""
    corners = [(x, 14.5 - y) for x, y in notched(33, 36)]
    street.polygon(*corners, **CROSSWISE)
    assert run()(SEGMENTS) == [(near(13), 5), (near(14), 6)]


@pytest.mark.parametrize(
    "notch",
    [
        (33, 36, 3.4, 4.5, 12),  # nur ein Viertel fehlt: ungenau gezeichnet
        (33, 33.4, 2, 4.5, 12),  # kurzer Zacken
        (30, 42, 2, 4.5, 10),  # so lang ist kein Einschnitt, die Fläche hat zwei Tiefen
        (33, 36, 4.2, 8, 12),  # trotzdem noch tief genug
    ],
)
def test_other_steps_are_no_notch(street, run, notch):
    *shape, capacity = notch
    street.polygon(*notched(*shape), **CROSSWISE)
    assert run()(SEGMENTS) == [(near(30), capacity)]


def test_notches_and_slanted_ends_of_a_diagonal_area(street, run):
    """Herrfurthstraße in Berlin, Umriss auf 1 cm gerundet: zwei Einschnitte, vorher 15."""
    outline = (
        (0, 0), (48.53, 0), (48.08, 0.16), (47.73, 0.44), (45.62, 3.01),
        (45.07, 3.01), (42.96, 2.98), (41.73, 4.3), (32.05, 4.33), (33.04, 2.87),
        (30.73, 2.84), (29.6, 4.29), (13.19, 4.35), (14.19, 2.78), (12.07, 2.75),
        (10.91, 4.36), (5.17, 4.46), (0.89, 0.34), (0.5, 0.11),
    )  # fmt: skip
    street.polygon(*((x + 20, y + 5) for x, y in outline), orientation="diagonal")
    query = run()
    assert query(CUTOUTS) == [("notch", 2)]
    assert query(SEGMENTS) == [(near(11.9), 3), (near(16.4), 4), (near(15.5), 4)]


@pytest.mark.parametrize(
    ("orientation", "depth", "expected"),
    [
        # 4 m lange Spitzen, die halbe Tiefe ist nach 2 m erreicht: vorher 12 und 6
        ("perpendicular", 3.8, (near(26), 11)),
        ("parallel", 1.8, (near(26), 5)),
    ],
)
def test_pointed_ends(street, run, orientation, depth, expected):
    corners = (20, 5), (50, 5), (46, 5 + depth), (24, 5 + depth)
    street.polygon(*corners, orientation=orientation)
    query = run()
    assert query(SEGMENTS) == [expected]
    assert query(CUTOUTS) == [("pointed_end", 2)]


def test_shape_follows_a_curved_kerb(osm, run):
    """Am Bogen zählt die Tiefe quer zum Bordstein, nicht quer zur Sehne."""
    osm.way(*((60 * x, 60 * y) for x, y in ARC), width="10", parking__left="separate")
    outer = [(65 * x, 65 * y) for x, y in ARC[4:17]]
    inner = [(69.5 * x, 69.5 * y) for x, y in ARC[4:17]]
    osm.polygon(*outer, *reversed(inner), **CROSSWISE)
    query = run()
    assert query(CUTOUTS) == []
    assert query("select count(*) from api.segment") == [(1,)]


def test_shallow_area_keeps_its_spaces(street, run):
    """Der Umriss ist auf 0,2 bis 0,4 m genau, und quer ragen Autos über den Bordstein."""
    street.area(20, 5, 30, 3.5, **CROSSWISE)
    query = run()
    assert query(SEGMENTS) == [(near(30), 12)]
    assert query(ISSUES) == []


@pytest.mark.parametrize(
    ("depth", "tags", "expected"),
    [
        (1.0, {}, (0, "1,0 m tief, ein längs geparktes Auto braucht dort 1,8 m")),
        # Längs ragen Autos über die Bucht hinaus. Gezählt wird trotzdem, der Hinweis ändert nichts.
        (1.0, {"capacity": "5"}, (5, None)),
        (2.3, CROSSWISE, (12, "2,3 m tief, ein quer geparktes Auto braucht dort mindestens 3,9 m")),
        (1.6, {}, (5, None)),
        # Motorräder brauchen weniger Platz.
        (1.0, {"access": "no", "motorcycle": "designated"}, (5, None)),
    ],
)
def test_narrow_area_is_reported(street, run, depth, tags, expected):
    """Unter 1,4 m passt auch bei ungenauem Umriss kein Auto, eine erfasste Anzahl gilt trotzdem."""
    capacity, detail = expected
    street.area(20, 5, 30, depth, **tags)
    query = run()
    assert query("select sum(capacity) from api.segment") == [(capacity,)]
    issue = ("area_too_shallow", f"quer zur Straße nur {detail}")
    assert query(ISSUES) == ([issue] if detail else [])


def test_single_space_across_a_bending_street_is_deep_enough(osm, run):
    """Way 1392015937 in Berlin: Neben dem Knick folgt der Streifen der langen Seite des Platzes."""
    bend = (0, 78), (-2, 49), (-3, 0), (-3, -4), (-2, -8.5), (0, -11), (3, -12), (19, -12)
    tags = {"highway": "service", "parking__left": "separate"}
    osm.way(*bend, **tags)
    osm.polygon((0, -1.3), (0, -4), (5.3, -4), (5.3, -1.3), capacity="1", **CROSSWISE)
    # Neben der geraden Straße liegt die lange Seite am Bordstein, quer passt dort kein Auto hin.
    osm.way((200, 0), (300, 0), **tags)
    along = osm.area(250, 3, 5.3, 2.7, capacity="1", **CROSSWISE)
    query = run()
    assert query("select count(*) from api.segment where capacity = 1") == [(2,)]
    issues = "select osm_id from api.tag_issue where code = 'area_too_shallow'"
    assert query(issues) == [(along,)]


def test_single_space_at_a_corner_is_deep_enough(osm, run):
    """Way 1455161400 in Berlin: Nah liegt die Querstraße, zugeordnet ist der Platz der anderen."""
    corner = (12.5, 19.9)
    yard = {"highway": "living_street", "name": "Hof", "parking__right": "separate"}
    osm.way((-16.8, -60.7), (-1.4, -20.1), (3.4, -7.1), (11.1, 15.8), corner, **yard)
    osm.way(corner, (39.6, 10.6), (80.9, 0.2), highway="tertiary", name="Ufer", parking__both="no")
    space = (13.9, 8.9), (18.6, 7.2), (19.5, 9.7), (14.8, 11.4)
    osm.polygon(*space, **{"street:name": "Hof"}, **CROSSWISE)
    query = run()
    assert query("select name, capacity from api.segment") == [("Hof", 1)]
    assert query(ISSUES) == []


def slanted(x, length, depth, angle):
    """Parallelogramm, Kante `length` an der Straße, Seiten im Winkel `angle` dazu."""
    offset = depth / tan(radians(angle))
    return (x, 5), (x + length, 5), (x + length + offset, 5 + depth), (x + offset, 5 + depth)


def test_short_slanted_areas_are_deep_enough(osm, run):
    """Eine Fläche für ein Auto besteht fast nur aus schrägen Enden, tief genug ist sie trotzdem."""
    osm.way((0, 0), (600, 0), **SEPARATE)
    # Way 1413345835 in Berlin: Seiten von 3,4 und 5,5 m, 4,5 m tief, gemeldet mit 2,8 m
    osm.polygon(*slanted(20, 3.44, 4.48, 55), orientation="diagonal", capacity="1")
    x = 40
    for angle in (40, 54, 70, 110, 126, 140):
        for spaces in (1, 2, 3, 8):
            osm.polygon(*slanted(x, spaces * 3.1, 4.4, angle), orientation="diagonal")
            x += spaces * 3.1 + 12
    query = run()
    assert query("select count(distinct area_id) from api.segment") == [(25,)]
    assert query(ISSUES) == []


def test_depth_of_a_slanted_area_does_not_depend_on_its_drawing(osm, run):
    """Wirklich zu schmale Flächen werden weiter gemeldet, egal wie der Umriss gezeichnet ist."""
    osm.way((0, 0), (200, 0), **SEPARATE)
    a, b, c, d = slanted(20, 3.1, 2.3, 54)
    osm.polygon(a, b, c, d, orientation="diagonal")
    osm.polygon(*((x + 30, y) for x, y in (c, d, a, b)), orientation="diagonal")
    osm.polygon(*((x + 60, y) for x, y in (d, c, b, a)), orientation="diagonal")
    osm.polygon(*((120 - x, y) for x, y in (a, b, c, d)), orientation="diagonal")
    between = [((x1 + x2) / 2, (y1 + y2) / 2) for (x1, y1), (x2, y2) in ((a, b), (b, c), (d, a))]
    corners = a, between[0], b, between[1], c, d, between[2]
    osm.polygon(*((x + 120, y) for x, y in corners), orientation="diagonal")
    needed = "ein schräg geparktes Auto braucht dort mindestens 3,6 m"
    detail = f"quer zur Straße nur 2,3 m tief, {needed}"
    assert run()(ISSUES) == [("area_too_shallow", detail)] * 5


def test_shape_never_takes_the_last_space(street, run):
    street.polygon((20, 5), (26, 5), (23, 8), orientation="parallel")
    street.polygon((60, 5), (62.5, 5), (61, 9), orientation="perpendicular", capacity="1")
    assert [capacity for _, capacity in run()(SEGMENTS)] == [1, 1]


def test_tagged_capacity_survives_a_notch(street, run):
    street.polygon(*notched(33, 36), **CROSSWISE, capacity="11")
    assert run()("select sum(capacity) from api.segment") == [(11,)]


@pytest.mark.parametrize(
    ("capacity", "tags", "detail"),
    [
        ("11", CROSSWISE, None),
        ("10", CROSSWISE, None),
        ("7", CROSSWISE, "capacity=7, berechnet wären es 12 (quer geparkt)"),
        # Schräg markiert, aber quer erfasst: Viele Plätze zugleich sind selten 3,3 m breit.
        ("9", CROSSWISE, "capacity=9, berechnet wären es 12 (quer geparkt)"),
        ("9", {"orientation": "diagonal"}, None),
        ("15", CROSSWISE, "capacity=15, berechnet wären es 12 (quer geparkt)"),
        # Behindertenparkplätze sind breiter, auf dem Mittelstreifen stehen oft mehrere Reihen.
        ("8", {**CROSSWISE, "disabled": "designated", "access": "no"}, None),
        ("20", {**CROSSWISE, "location": "median"}, None),
    ],
)
def test_different_capacity_is_used_and_reported(street, run, capacity, tags, detail):
    street.area(20, 5, 30, 4.5, capacity=capacity, **tags)
    query = run()
    assert query("select capacity, capacity_source from api.segment") == [(int(capacity), "tag")]
    found = query("select detail from api.tag_issue where code = 'capacity_differs'")
    assert found == ([(detail,)] if detail else [])


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"est_capacity": "7"}, (7, "tag_estimated")),
        ({"est_capacity": "7", "capacity": "11"}, (11, "tag")),
        ({"est_capacity": "etwa 7"}, (12, "estimated")),
        ({"est_capacity": "9000"}, (12, "estimated")),
    ],
)
def test_estimate_of_a_mapper_counts_without_capacity(street, run, tags, expected):
    """Eine Schätzung geht der Berechnung vor, gemeldet wird eine Abweichung nicht."""
    street.area(20, 5, 30, 4.5, **CROSSWISE, **tags)
    query = run()
    assert query("select capacity, capacity_source from api.segment") == [expected]
    assert query("select capacity, capacity_source from api.parking_area") == [expected]
    assert query("select count(*) from api.space") == [(expected[0],)]
    assert query(ISSUES) == []


def test_strongly_different_capacity_is_reported_once(street, run):
    street.area(20, 5, 30, 4.5, capacity="40", **CROSSWISE)
    assert [code for code, _ in run()(ISSUES)] == ["capacity_beyond_length"]


def test_capacity_is_not_compared_beside_the_kerb(street, run):
    """Was hinter der Kreuzung oder neben einer Zufahrt fehlt, sagt nichts über die Anzahl."""
    street.way((35, 0), (35, 30), highway="service")
    street.area(20, 5, 30, 4.5, capacity="12", **CROSSWISE)
    assert run()(ISSUES) == []
