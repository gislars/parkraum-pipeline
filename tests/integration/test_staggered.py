"""Versetztes Parken in schmalen Straßen (ADR 0017)."""

import itertools

import pytest

BOTH = {"width": "5", "parking__both": "lane", "parking__both__orientation": "parallel"}
STAGGERED = {**BOTH, "parking__both__staggered": "yes"}
CAPACITY = "select side, capacity, is_staggered from api.segment order by way_id, side"
PLACES = """
    select side, st_x(st_transform(p.geom, 25833)) from core.space as p
    join api.segment as s on p.segment_id = s.id order by 2
"""


def near(value):
    return pytest.approx(value, abs=0.1)


def test_every_second_vehicle_counts(osm, run):
    """Auf 100 m passen je Seite 19 Fahrzeuge, versetzt sind es zusammen 19."""
    osm.way((0, 0), (100, 0), **STAGGERED)
    query = run()
    assert query(CAPACITY) == [("left", 10, True), ("right", 9, True)]
    assert query("select length_m from api.segment") == [(near(100),)] * 2
    places = query(PLACES)
    assert [side for side, _ in places] == ["left", "right"] * 9 + ["left"]
    steps = [b[1] - a[1] for a, b in itertools.pairwise(places)]
    assert steps == [near(100 / 19)] * 18


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"parking__both__staggered": "no"}, 19),
        ({"parking__both": None, "parking__left": "lane", "parking__right": "no"}, 19),
        ({"parking__both": None, "parking__left": "lane", "parking__right": "separate"}, 19),
        ({"parking__both": None, "parking__left": "lane"}, 19),
        ({"parking__right__restriction": "no_stopping"}, 19),
    ],
)
def test_single_side_counts_fully(osm, run, tags, expected):
    merged = {**STAGGERED, **tags}
    osm.way((0, 0), (100, 0), **{key: value for key, value in merged.items() if value})
    rows = run()("select capacity, is_staggered from api.segment where side = 'left'")
    assert rows == [(expected, False)]


def test_tagged_capacity_is_halved(osm, run):
    osm.way((0, 0), (100, 0), **STAGGERED, parking__both__capacity="15")
    query = run()
    assert query(CAPACITY) == [("left", 8, True), ("right", 7, True)]
    assert query("select count(*) from api.space") == [(15,)]


@pytest.mark.parametrize("is_reversed", [False, True])
def test_way_border_does_not_matter(osm, run, is_reversed):
    osm.way((0, 0), (43, 0), **STAGGERED)
    ends = ((100, 0), (43, 0)) if is_reversed else ((43, 0), (100, 0))
    osm.way(*ends, **STAGGERED)
    query = run()
    assert query("select sum(capacity) from api.segment") == [(19,)]
    places = [row[1] for row in query(PLACES)]
    assert [b - a for a, b in itertools.pairwise(places)] == [near(100 / 19)] * 18


def test_staggered_and_normal_strips_are_counted_apart(osm, run):
    osm.way((0, 0), (50, 0), **STAGGERED)
    osm.way((50, 0), (100, 0), **BOTH)
    assert run()(CAPACITY) == [
        ("left", 5, True),
        ("right", 4, True),
        ("left", 9, False),
        ("right", 9, False),
    ]


def test_strip_interrupted_by_a_crossing(osm, run):
    osm.way((0, 0), (100, 0), **STAGGERED)
    osm.node((50, 0), highway="crossing")
    query = run()
    assert query("select sum(capacity), count(*) from api.segment") == [(18, 4)]
    assert query("select count(*) from api.space") == [(18,)]


@pytest.mark.parametrize(
    ("tags", "is_reported"),
    [
        ({}, True),
        ({"width": "6"}, False),  # genau 2 m, das kann stimmen
        ({"width": ""}, False),
        ({"parking__both__staggered": "yes"}, False),
        ({"parking__both": "street_side"}, False),
        ({"parking__right": "no"}, False),
    ],
)
def test_narrow_lane_is_reported(osm, run, tags, is_reported):
    way = osm.way((0, 0), (100, 0), **{**BOTH, **tags})
    rows = run()(
        "select osm_type, osm_id, detail from api.tag_issue where code = 'lane_too_narrow'"
    )
    text = "laut width=5 bleiben zwischen den längs geparkten Autos beider Seiten nur 1,0 m frei"
    assert rows == ([("W", way, text)] if is_reported else [])


MIXED = {
    "parking__both": "lane",
    "parking__left__orientation": "parallel",
    "parking__right__orientation": "perpendicular",
}
DIAGONAL = {"parking__both": "lane", "parking__both__orientation": "diagonal"}


@pytest.mark.parametrize(
    ("tags", "sides", "left"),
    [
        ({"width": "8.5", **MIXED}, "links längs und rechts quer", "1,5"),  # Sinsheimer Weg
        ({"width": "10", **DIAGONAL}, "links schräg und rechts schräg", "1,0"),
        ({"width": "9", **MIXED}, None, None),  # genau 2 m
        ({"width": "", **MIXED}, None, None),
        ({"width": "8.5", **MIXED, "parking__both": "street_side"}, None, None),
        # nur eine Seite
        (
            {
                "width": "6",
                "parking__right": "lane",
                "parking__right__orientation": "perpendicular",
            },
            None,
            None,
        ),
    ],
)
def test_narrow_lane_beside_other_parking_is_reported(osm, run, tags, sides, left):
    """Quer oder schräg käme hier erst recht niemand in die Lücke."""
    osm.way((0, 0), (100, 0), **tags)
    text = f"laut width={tags['width']} bleiben beim Parken {sides} nur etwa {left} m frei"
    rows = run()("select code, detail from api.tag_issue")
    assert rows == ([("lane_too_narrow", text)] if sides else [])


@pytest.mark.parametrize(
    ("tags", "sides", "needed"),
    [
        ({"width": "6", **MIXED}, "links längs und rechts quer", 7),  # Heidelberger Straße
        ({"width": "7", **MIXED}, "links längs und rechts quer", 7),
        ({"width": "9", **MIXED}, None, None),
        ({**BOTH, "width": "3.5"}, "links längs und rechts längs", 4),
    ],
)
def test_parking_beyond_the_tagged_width_is_reported(osm, run, tags, sides, needed):
    """Hier widersprechen sich die Angaben, versetztes Parken erklärt das nicht."""
    osm.way((0, 0), (100, 0), **tags)
    text = (
        f"laut width={tags['width']} ist die Fahrbahn zu schmal für das Parken {sides},"
        f" das braucht etwa {needed} m"
    )
    rows = run()("select code, detail from api.tag_issue")
    assert rows == ([("parking_beyond_width", text)] if sides else [])
