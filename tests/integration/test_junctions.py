"""Schräge Einmündungen, Radwege an Kreuzungen und Wendekreise (ADR 0028)."""

from math import cos, pi, radians, sin

import pytest

# Mit fester Breite, damit die Abstände nicht vom Standardwert abhängen: Bordstein bei 5,5 m.
WIDTH = {"width": "11"}
PARALLEL = {**WIDTH, "parking__both": "lane", "parking__both__orientation": "parallel"}
SIDES = "select side, length_m from api.segment order by side, st_xmin(geom)"


def near(value):
    return pytest.approx(value, abs=0.3)


def lengths(rows, side):
    return [length for found, length in rows if found == side]


@pytest.mark.parametrize(
    ("degrees", "is_split"),
    [(90, False), (60, False), (45, False), (30, False), (150, False), (45, True)],
)
def test_opposite_side_stays_free_for_parking(osm, run, degrees, is_split):
    parts = (
        [((0, 0), (100, 0)), ((100, 0), (200, 0))] if is_split else [((0, 0), (100, 0), (200, 0))]
    )
    for part in parts:
        osm.way(*part, **PARALLEL)
    angle = radians(degrees)
    osm.way((100, 0), (100 + 80 * cos(angle), -80 * sin(angle)), **WIDTH)
    rows = run()(SIDES)
    assert sum(lengths(rows, "left")) == near(200)
    assert sum(lengths(rows, "right")) < 180


@pytest.mark.parametrize("is_split", [False, True])
def test_crossing_street_clears_both_sides(osm, run, is_split):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    if is_split:
        osm.way((60, -40), (100, 0), **WIDTH)
        osm.way((100, 0), (140, 40), **WIDTH)
    else:
        osm.way((60, -40), (100, 0), (140, 40), **WIDTH)
    rows = run()(SIDES)
    assert sum(lengths(rows, "left")) < 180
    assert sum(lengths(rows, "right")) < 180


def test_cycle_track_extends_the_clearance_before_the_junction(osm, run):
    """Rechts wird nach Osten gefahren, links nach Westen: 8 m davor, 5 m dahinter."""
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL, cycleway__both="track")
    osm.way((100, -80), (100, 0), (100, 80), **WIDTH)
    rows = run()(SIDES)
    assert lengths(rows, "right") == [near(86.5), near(89.5)]
    assert lengths(rows, "left") == [near(89.5), near(86.5)]


def test_other_cycleways_keep_the_usual_clearance(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL, cycleway__both="lane")
    osm.way((100, -80), (100, 0), (100, 80), **WIDTH)
    assert [length for _, length in run()(SIDES)] == [near(89.5)] * 4


def test_cycle_track_counts_on_its_own_side_only(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL, cycleway__right="track")
    osm.way((100, -80), (100, 0), (100, 80), **WIDTH)
    rows = run()(SIDES)
    assert lengths(rows, "right") == [near(86.5), near(89.5)]
    assert lengths(rows, "left") == [near(89.5), near(89.5)]


def test_cycle_track_at_the_end_of_a_street(osm, run):
    """Vor der Kreuzung endet die rechte Seite, links beginnt die Straße hinter ihr."""
    osm.way((0, 0), (100, 0), **PARALLEL, cycleway__both="track")
    osm.way((100, -80), (100, 0), (100, 80), **WIDTH)
    rows = run()(SIDES)
    assert lengths(rows, "right") == [near(86.5)]
    assert lengths(rows, "left") == [near(89.5)]


def test_cycle_track_does_not_extend_driveways(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL, cycleway__both="track")
    osm.way((100, 0), (100, -80), highway="service", service="driveway")
    assert lengths(run()(SIDES), "right") == [near(98), near(98)]


@pytest.mark.parametrize(("highway", "radius"), [("turning_circle", 10), ("turning_loop", 15)])
def test_turning_place_is_cut_out(osm, run, highway, radius):
    osm.way((0, 0), (100, 0), **PARALLEL)
    osm.node((100, 0), highway=highway)
    query = run()
    assert query(SIDES) == [("left", near(100 - radius)), ("right", near(100 - radius))]
    assert query("select distinct reason, kind from api.cutout") == [("turning", highway)]


def test_turning_place_leaves_the_next_way_alone(osm, run):
    """Ein eigener kurzer Way am Ende zeigt schon, wo nicht geparkt wird."""
    osm.way((0, 0), (95, 0), **PARALLEL)
    osm.way((95, 0), (100, 0), parking__both="no", **WIDTH)
    osm.node((100, 0), highway="turning_circle")
    assert run()(SIDES) == [("left", near(95)), ("right", near(95))]


@pytest.mark.parametrize("split_m", [2, 4, 8])
def test_crossing_street_split_nearby_clears_like_a_whole_one(osm, run, split_m):
    """In OSM ist eine Straße oft kurz hinter der Kreuzung geteilt, etwa an einer Querung."""
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, -80), (100, -split_m), **WIDTH)
    osm.way((100, -split_m), (100, 0), (100, split_m), **WIDTH)
    osm.way((100, split_m), (100, 80), **WIDTH)
    assert [length for _, length in run()(SIDES)] == [near(89.5)] * 4


@pytest.mark.parametrize("is_reversed", [False, True])
def test_street_ending_at_a_split_street(osm, run, is_reversed):
    """Hinter der Einmündung teilen sich die Fahrbahnen, wie Allerstraße und Hermannstraße."""
    osm.way((0, 0), (100, 0), **PARALLEL)
    osm.way((100, 4), (100, 0), (100, -80), **WIDTH)
    beyond = [(100, 4), (99, 20), (99, 80)]
    osm.way(*(reversed(beyond) if is_reversed else beyond), **WIDTH)
    osm.way((100, 4), (106, 20), (106, 80), **WIDTH)
    rows = run()(SIDES)
    assert lengths(rows, "left") == [pytest.approx(89.5, abs=1)]
    assert lengths(rows, "right") == [near(89.5)]


def test_split_driveway_is_kept_clear(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, 0), (100, 3), highway="service", service="driveway")
    osm.way((100, 3), (100, 40), highway="service", service="driveway")
    rows = run()(SIDES)
    assert lengths(rows, "left") == [near(98), near(98)]
    assert lengths(rows, "right") == [near(200)]


@pytest.mark.parametrize(
    ("tags", "is_cleared"),
    [
        ({"highway": "track"}, True),
        ({"highway": "track", "motor_vehicle": "agricultural;forestry"}, True),
        ({"highway": "track", "motor_vehicle": "no"}, False),
        ({"highway": "track", "access": "no", "emergency": "yes"}, True),
        ({"highway": "path", "emergency": "designated"}, True),
        ({"highway": "footway", "motor_vehicle": "private"}, True),
        ({"highway": "footway"}, False),
        ({"highway": "cycleway", "motor_vehicle": "no"}, False),
        ({"highway": "steps", "emergency": "yes"}, False),
    ],
)
def test_way_for_vehicles_is_kept_clear(osm, run, tags, is_cleared):
    """Feuerwehrzufahrten und Feldwege sind keine Straßen, brauchen aber freie Einfahrt."""
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, 0), (100, 40), **tags)
    query = run()
    rows = query(SIDES)
    assert lengths(rows, "left") == ([near(98), near(98)] if is_cleared else [near(200)])
    assert lengths(rows, "right") == [near(200)]
    assert query("select distinct reason from api.cutout") == ([("driveway",)] * is_cleared)
    assert query("select count(*) from api.kerb_line") == [(2,)]


def test_way_for_vehicles_crossing_the_street(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, -40), (100, 0), (100, 40), highway="track", width="6")
    rows = run()(SIDES)
    assert lengths(rows, "left") == [near(97), near(97)]
    assert lengths(rows, "right") == [near(97), near(97)]


def test_way_for_vehicles_needs_a_connection(osm, run):
    """Ohne gemeinsamen Knoten führt der Weg über oder unter der Straße hindurch."""
    osm.way((0, 0), (200, 0), **PARALLEL)
    osm.way((100, -40), (100, 40), highway="track")
    rows = run()(SIDES)
    assert lengths(rows, "left") == [near(200)]
    assert lengths(rows, "right") == [near(200)]


def test_way_for_vehicles_where_the_street_is_split(osm, run):
    osm.way((0, 0), (100, 0), **PARALLEL)
    osm.way((100, 0), (101, 0), **PARALLEL)
    osm.way((101, 0), (200, 0), **PARALLEL)
    osm.way((100, 0), (100, 40), highway="track")
    rows = run()(SIDES)
    assert sum(lengths(rows, "left")) == near(196)
    assert sum(lengths(rows, "right")) == near(200)


@pytest.mark.parametrize(("x", "is_split"), [(80, True), (101, False)])
def test_way_for_vehicles_at_an_area(osm, run, x, is_split):
    """Eine eingezeichnete Fläche wird nur geteilt, wo der Weg hindurchführt."""
    osm.way((0, 0), (100, 0), (200, 0), **WIDTH, parking__left="separate")
    osm.area(x, 5.5, 40, 2)
    osm.way((100, 0), (100, 40), highway="track")
    lefts = lengths(run()(SIDES), "left")
    assert lefts == ([near(18), near(18)] if is_split else [near(40)])


def test_street_turning_off_does_not_clear_beyond_the_turn(osm, run):
    """Biegt es an der Teilung scharf ab, geht es dort nicht geradeaus weiter."""
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, 0), (100, 12), **WIDTH)
    osm.way((100, 12), (160, 12), **WIDTH)
    assert lengths(run()(SIDES), "left") == [near(89.5), near(89.5)]


def split_main_street(osm, split_m, middle, *, is_reversed=False, **tags):
    """Straße von x = 0 bis 200, in der Mitte ein eigenes kurzes Stück um die Kreuzung."""
    west, east = [(0, 0), (100 - split_m, 0)], [(100 + split_m, 0), (200, 0)]
    osm.way(*(reversed(west) if is_reversed else west), **PARALLEL, **tags)
    osm.way((100 - split_m, 0), (100, 0), (100 + split_m, 0), **middle, **tags)
    osm.way(*(reversed(east) if is_reversed else east), **PARALLEL, **tags)


@pytest.mark.parametrize("is_reversed", [False, True])
@pytest.mark.parametrize(
    ("split_m", "middle"), [(2, PARALLEL), (8, PARALLEL), (2, {"parking__both": "no"})]
)
def test_own_street_split_nearby_is_cleared_too(osm, run, split_m, middle, is_reversed):
    split_main_street(osm, split_m, middle, is_reversed=is_reversed)
    osm.way((100, -80), (100, 0), (100, 80), **WIDTH)
    assert [length for _, length in run()(SIDES)] == [near(89.5)] * 4


def test_mapped_end_of_parking_before_a_junction_is_kept(osm, run):
    """Wer das Parkverbot bis 8 m vor der Kreuzung einzeichnet, hat es schon genauer erfasst."""
    split_main_street(osm, 8, {"parking__both": "no"})
    osm.way((100, -80), (100, 0), (100, 80), **WIDTH)
    assert [length for _, length in run()(SIDES)] == [near(92)] * 4


def test_own_street_ending_at_the_junction_is_cleared_when_split(osm, run):
    osm.way((0, 0), (97, 0), **PARALLEL)
    osm.way((97, 0), (100, 0), parking__both="no", **WIDTH)
    osm.way((100, -80), (100, 0), (100, 80), **WIDTH)
    assert run()(SIDES) == [("left", near(89.5)), ("right", near(89.5))]


@pytest.mark.parametrize("is_reversed", [False, True])
def test_opposite_side_stays_free_when_the_street_is_split(osm, run, is_reversed):
    split_main_street(osm, 4, PARALLEL)
    osm.way(*([(100, -80), (100, 0)] if is_reversed else [(100, 0), (100, -80)]), **WIDTH)
    rows = run()(SIDES)
    assert sum(lengths(rows, "left")) == near(200)
    assert lengths(rows, "right") == [near(89.5), near(89.5)]


def test_cycle_track_clearance_reaches_beyond_a_split(osm, run):
    split_main_street(osm, 4, PARALLEL, cycleway__both="track")
    osm.way((100, -80), (100, 0), (100, 80), **WIDTH)
    rows = run()(SIDES)
    assert lengths(rows, "right") == [near(86.5), near(89.5)]
    assert lengths(rows, "left") == [near(89.5), near(86.5)]


@pytest.mark.parametrize(("split_halves", "inside"), [(0, 21.0), (1, 21.0), (2, 23.3)])
def test_turning_loop_does_not_clear_itself(osm, run, split_halves, inside):
    """Hinter einer Teilung führt die eine Hälfte geradeaus auf die andere und so zurück."""
    upper = [(100 - 15 * cos(pi * i / 8), 15 * sin(pi * i / 8)) for i in range(9)]
    lower = [(0, 0), *((x, -y) for x, y in upper)]
    parts = [upper[:2], upper[1:]] if split_halves else [upper]
    for part in parts:
        osm.way(*part, **PARALLEL)
    for part in [lower[:3], lower[2:]] if split_halves == 2 else [lower]:
        osm.way(*part, **WIDTH)
    assert run()(SIDES) == [("left", near(51.8)), ("right", near(inside))]


JUNCTIONS = "select count(*) from api.cutout where reason = 'junction'"


def carriageway_split(osm, *, name="Hermannstraße", oneway="yes"):
    """Hinter x = 100 läuft jede Richtung auf einer eigenen Fahrbahn, wie am Hermannplatz."""
    osm.way((0, 0), (100, 0), name="Hermannstraße", cycleway__both="track", **PARALLEL)
    parking = {"parking__right": "lane", "parking__right__orientation": "parallel"}
    if oneway == "-1":
        parking = {"parking__left": "lane", "parking__left__orientation": "parallel"}
    for line in ([(100, 0), (112, -5), (200, -5)], [(200, 5), (112, 5), (100, 0)]):
        points = reversed(line) if oneway == "-1" else line
        osm.way(*points, name=name, oneway=oneway, cycleway__both="track", **parking, **WIDTH)


@pytest.mark.parametrize("oneway", ["yes", "-1"])
def test_split_carriageways_do_not_clear_each_other(osm, run, oneway):
    carriageway_split(osm, oneway=oneway)
    query = run()
    assert query(JUNCTIONS) == [(0,)]
    # Je Fahrbahn zwei: Hinter dem geraden Stück springt der Bordstein zur Seite (ADR 0032).
    assert query("select count(*) from api.segment") == [(6,)]


@pytest.mark.parametrize(
    ("name", "oneway", "length_m"),
    [
        ("Hermannstraße", "yes", 100),
        ("Hermannstraße", "-1", 100),
        ("Hermannstraße", "no", 91),  # eine Straße mit Gegenverkehr teilt sich nicht
        ("Andere Straße", "yes", 91),
    ],
)
def test_both_carriageways_in_one_way_do_not_clear_the_street(osm, run, name, oneway, length_m):
    """Wie an der Kehre der Parchimer Allee in Berlin (Way 85327967)."""
    street = osm.way((0, 0), (100, 0), name="Hermannstraße", **PARALLEL)
    fork = (200, 20), (112, 5), (100, 0), (112, -5), (200, -20)
    around = osm.way(*fork, name=name, oneway=oneway, **PARALLEL)
    query = run()
    lengths = "select length_m from api.segment where way_id = {} order by 1"
    assert query(lengths.format(street)) == [(near(length_m),), (near(length_m),)]
    # Innen ein Streifen, außen zwei: Um die Gabelung herum lägen sie auf der Fahrbahn.
    assert len(query(lengths.format(around))) == 3


def test_street_crossing_at_a_carriageway_split_is_still_cleared(osm, run):
    carriageway_split(osm)
    osm.way((100, -80), (100, 0), (100, 80), name="Querstraße", **WIDTH)
    query = run()
    sides = """select length_m from api.segment
        where way_id = (select min(way_id) from api.segment) order by side"""
    assert query(JUNCTIONS) != [(0,)]
    assert [length for (length,) in query(sides)] == [near(89.5), near(86.5)]


def test_fork_into_another_street_is_still_a_junction(osm, run):
    carriageway_split(osm, name="Andere Straße")
    assert run()(JUNCTIONS) != [(0,)]
