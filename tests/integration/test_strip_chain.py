"""Gleiche Parkstreifen über mehrere Ways werden gemeinsam gezählt (ADR 0013)."""

from itertools import pairwise

import pytest

from parkraum import tools
from parkraum.config import load_parameters
from parkraum.pipeline import process

LANE = {"width": "10", "parking__left": "lane", "parking__left__orientation": "parallel"}
MIRRORED = {"width": "10", "parking__right": "lane", "parking__right__orientation": "parallel"}
CAPACITY = "select way_id, capacity from api.segment order by way_id"
# Abstand benachbarter Stellplätze entlang der Straße
STEPS = """
    select x - lag(x) over (order by x) from (
        select st_x(st_transform(geom, 25833)) as x from core.space
    ) as s offset 1
"""


@pytest.mark.parametrize("is_reversed", [False, True])
def test_vehicle_on_the_border_belongs_to_one_way(osm, run, is_reversed):
    """14 m und 13 m: einzeln je 2 Fahrzeuge, gemeinsam 5."""
    first = osm.way((0, 0), (14, 0), **LANE)
    if is_reversed:
        second = osm.way((27, 0), (14, 0), **MIRRORED)
    else:
        second = osm.way((14, 0), (27, 0), **LANE)
    query = run()
    assert query(CAPACITY) == [(first, 3), (second, 2)]
    assert query("select length_m from api.segment order by way_id") == [
        (pytest.approx(14, abs=0.1),),
        (pytest.approx(13, abs=0.1),),
    ]
    assert [row[0] for row in query(STEPS)] == [pytest.approx(5.4, abs=0.1)] * 4
    angles = query("select distinct round(angle_deg::numeric) % 180 from api.space")
    assert angles == [(90,)]


@pytest.mark.parametrize(
    "tags",
    [
        {"name": "Andere Straße"},
        {"surface": "sett"},
        {"width": "12"},
        {"parking__right": "no"},
    ],
)
def test_road_attributes_may_differ(osm, run, tags):
    osm.way((0, 0), (14, 0), **LANE)
    osm.way((14, 0), (27, 0), **{**LANE, **tags})
    assert run()("select sum(capacity) from api.segment") == [(5,)]


@pytest.mark.parametrize(
    "tags",
    [
        {"parking__left__orientation": "perpendicular"},
        {"parking__left": "on_kerb"},
        {"parking__left__fee": "yes"},
        {"parking__left__access": "private"},
        {"parking__left__zone": "12"},
        {"parking__left__maxstay": "2 hours"},
        {"parking__left__restriction": "loading_only"},
        {"parking__left__maxstay__conditional": "2 hours @ (Sa)"},
        {"parking__left__access": "no", "parking__left__motorcar": "designated"},
        {"parking__left__capacity": "2"},
    ],
)
def test_different_parking_is_counted_separately(osm, run, tags):
    first = osm.way((0, 0), (14, 0), **LANE)
    osm.way((14, 0), (27, 0), **{**LANE, **tags})
    assert run()(CAPACITY)[0] == (first, 2)


def test_short_piece_at_the_border_is_kept(osm, run):
    """Allein wäre das Reststück zu kurz und fiele weg (#66)."""
    osm.way((0, 0), (14, 0), **LANE)
    osm.way((14, 0), (15, 0), **LANE)
    osm.way((15, 0), (27, 0), **LANE)
    query = run()
    assert query("select count(*), sum(capacity) from api.segment") == [(3, 5)]
    assert query("select sum(length_m) from api.segment") == [(pytest.approx(27, abs=0.1),)]


def test_gap_separates_strips(osm, run):
    osm.way((0, 0), (14, 0), **LANE)
    osm.way((14, 0), (28, 0), **LANE)
    osm.node((14, 0), highway="crossing", crossing="marked")
    assert [row[1] for row in run()(CAPACITY)] == [2, 2]


def test_strips_do_not_continue_around_the_corner(osm, run):
    osm.way((0, 0), (14, 0), **LANE)
    osm.way((14, 0), (14, 60), **LANE)
    assert run()(CAPACITY)[0][1] == 2


def test_own_continuation_does_not_cut_the_strip(osm, run):
    """Gegenüber einer Einmündung läuft der Streifen durch, auch wenn dort der Way wechselt."""
    osm.way((0, 0), (50, 0), **LANE)
    osm.way((50, 0), (100, 5), **LANE)
    osm.way((50, 0), (50, -50))
    query = run()
    assert query("select count(*) from core.cutout where reason = 'junction'") == [(0,)]
    assert query("select sum(capacity) from api.segment") == [(19,)]


def test_fork_still_cuts_the_weaker_branch(osm, run):
    osm.way((0, 0), (50, 0), **LANE)
    osm.way((50, 0), (100, 0), **LANE)
    branch = osm.way((50, 0), (90, 25), **LANE)
    query = run()
    assert query("select strip_id / 8 from core.cutout where reason = 'junction'").count((branch,))


def test_ring_of_several_ways(osm, run):
    corners = [(30, 0), (60, 0), (80, 20), (80, 50), (60, 70), (30, 70), (10, 50), (10, 20)]
    for start, end in pairwise([*corners, corners[0]]):
        osm.way(start, end, **MIRRORED)
    query = run()
    length, capacity = query("select sum(length_m), sum(capacity) from api.segment")[0]
    assert query("select count(*) from api.segment") == [(8,)]
    assert capacity == int((length - 4.4) / 5.2) + 1


def test_long_chain_over_many_cells(conn, osm, run, diff_server, monkeypatch):
    """Eine Änderung am Anfang wirkt bis ans Ende, auch weit außerhalb von context_m."""
    ends = range(0, 4001, 200)
    ways = [osm.way((a, 0), (b, 0), **LANE) for a, b in pairwise(ends)]
    osm.tag(ways[10], parking__left__capacity="12000")  # Tippfehler, zählt wie ohne Angabe
    query = run()
    assert query("select sum(capacity) from api.segment") == [(769,)]
    spaces = (
        "select s.way_id, p.id, st_astext(st_snaptogrid(p.geom, 1e-7))"
        " from core.space as p join core.segment as s on p.segment_id = s.id order by p.id"
    )
    before, positions = osm.objects(), query(spaces)
    osm.tag(ways[0], parking__left="no")
    diff_server.publish(osm, before)
    tools.update(conn, diff_server.url)
    with monkeypatch.context() as patch:
        patch.setattr("parkraum.pipeline.BATCH_SIZE", 1)
        assert process(conn, load_parameters()).cells > 3
    updated = query(spaces)
    last_way = [[row for row in rows if row[0] == ways[-1]] for rows in (positions, updated)]
    assert last_way[0] != last_way[1]
    assert process(conn, load_parameters(), everything=True).failures == {}
    assert query(spaces) == updated
