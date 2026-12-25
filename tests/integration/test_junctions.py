"""Schräge Einmündungen, Radwege an Kreuzungen und Wendekreise (ADR 0028)."""

from math import cos, radians, sin

import pytest

PARALLEL = {"parking__both": "lane", "parking__both__orientation": "parallel"}
SIDES = "select side, length_m from api.segment order by side, st_xmin(geom)"


def near(value):
    return pytest.approx(value, abs=0.3)


def lengths(rows, side):
    return [length for found, length in rows if found == side]


@pytest.mark.parametrize("is_split", [False, True])
@pytest.mark.parametrize("degrees", [90, 60, 45, 30, 150])
def test_opposite_side_stays_free_for_parking(osm, run, degrees, is_split):
    parts = (
        [((0, 0), (100, 0)), ((100, 0), (200, 0))] if is_split else [((0, 0), (100, 0), (200, 0))]
    )
    for part in parts:
        osm.way(*part, **PARALLEL)
    angle = radians(degrees)
    osm.way((100, 0), (100 + 80 * cos(angle), -80 * sin(angle)))
    rows = run()(SIDES)
    assert sum(lengths(rows, "left")) == near(200)
    assert sum(lengths(rows, "right")) < 180


@pytest.mark.parametrize("is_split", [False, True])
def test_crossing_street_clears_both_sides(osm, run, is_split):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    if is_split:
        osm.way((60, -40), (100, 0))
        osm.way((100, 0), (140, 40))
    else:
        osm.way((60, -40), (100, 0), (140, 40))
    rows = run()(SIDES)
    assert sum(lengths(rows, "left")) < 180
    assert sum(lengths(rows, "right")) < 180


@pytest.mark.parametrize("value", ["track", "separate"])
def test_cycle_track_extends_the_clearance_before_the_junction(osm, run, value):
    """Rechts wird nach Osten gefahren, links nach Westen: 8 m davor, 5 m dahinter."""
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL, cycleway__both=value)
    osm.way((100, -80), (100, 0), (100, 80))
    rows = run()(SIDES)
    assert lengths(rows, "right") == [near(86.5), near(89.5)]
    assert lengths(rows, "left") == [near(89.5), near(86.5)]


@pytest.mark.parametrize("value", ["lane", "no", "shared_lane"])
def test_other_cycleways_keep_the_usual_clearance(osm, run, value):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL, cycleway__both=value)
    osm.way((100, -80), (100, 0), (100, 80))
    assert [length for _, length in run()(SIDES)] == [near(89.5)] * 4


def test_cycle_track_counts_on_its_own_side_only(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL, cycleway__right="track")
    osm.way((100, -80), (100, 0), (100, 80))
    rows = run()(SIDES)
    assert lengths(rows, "right") == [near(86.5), near(89.5)]
    assert lengths(rows, "left") == [near(89.5), near(89.5)]


def test_cycle_track_at_the_end_of_a_street(osm, run):
    """Vor der Kreuzung endet die rechte Seite, links beginnt die Straße hinter ihr."""
    osm.way((0, 0), (100, 0), **PARALLEL, cycleway__both="track")
    osm.way((100, -80), (100, 0), (100, 80))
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
    osm.way((95, 0), (100, 0), parking__both="no")
    osm.node((100, 0), highway="turning_circle")
    assert run()(SIDES) == [("left", near(95)), ("right", near(95))]
