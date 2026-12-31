"""Stellplätze eingezeichneter Parkflächen aus Fläche, Tiefe und Winkel (ADR 0040).

Die Straße ist 10 m breit, der Bordstein liegt bei y = 5.
"""

from math import radians, tan

import pytest

SEPARATE = {"width": "10", "parking__left": "separate"}
CROSSWISE = {"orientation": "perpendicular"}
DIAGONAL = {"orientation": "diagonal"}
CAPACITIES = "select capacity from api.segment order by id"
DIFFERS = "select count(*) from api.tag_issue where code = 'capacity_differs'"


def leaning(start, end, x=20, length=42.1, depth=4.5):
    """Vier Ecken; `start` und `end` sind die Winkel der Seiten zur Straße, 90 ist gerade."""
    return (
        (x, 5),
        (x + length, 5),
        (x + length + depth / tan(radians(end)), 5 + depth),
        (x + depth / tan(radians(start)), 5 + depth),
    )


@pytest.fixture
def street(osm):
    osm.way((0, 0), (100, 0), **SEPARATE)
    return osm


@pytest.mark.parametrize(
    ("length", "depth", "tags", "expected"),
    [
        (30, 2, {}, 5),  # 30 / 5,6 = 5,4
        (31, 2, {}, 6),  # 5,5 wird aufgerundet
        (30, 5, CROSSWISE, 12),  # 30 / 2,45 = 12,2
        (31, 5, CROSSWISE, 13),
        (30, 5, {**CROSSWISE, "disabled": "designated", "access": "no"}, 8),  # 30 / 3,6
        (30, 2, {"disabled": "designated", "access": "no"}, 5),  # längs gilt dasselbe Maß
        (5.2, 2.5, CROSSWISE, 1),  # für zwei Querplätze zu flach
        (5.2, 4.5, CROSSWISE, 2),
        (2, 1.8, {}, 1),  # mindestens einer
    ],
)
def test_capacity_follows_from_length_and_space(street, run, length, depth, tags, expected):  # noqa: PLR0913, PLR0917
    street.area(20, 5, length, depth, **tags)
    assert run()(CAPACITIES) == [(expected,)]


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (90, 90, 14),  # kein Winkel erkennbar: 52° und 3,11 m je Platz
        (60, 60, 15),  # 2,83 m je Platz
        (41, 41, 11),  # 3,73 m
        (90, 60, 15),  # nur ein Ende ist schräg
        (60, 90, 14),
        (30, 30, 14),  # so flach steht niemand
    ],
)
def test_diagonal_spaces_use_the_angle_of_the_outline(street, run, start, end, expected):
    street.polygon(*leaning(start, end), **DIAGONAL)
    assert run()(CAPACITIES) == [(expected,)]


@pytest.mark.parametrize(
    ("side", "oneway", "expected"),
    [
        # Rechtsverkehr: Links der Linie fährt man gegen ihre Richtung, der Anfang liegt rechts.
        ("left", {}, 13),
        ("left", {"oneway": "yes"}, 17),
        ("left", {"oneway": "-1"}, 13),
        ("right", {}, 17),
    ],
)
def test_first_end_in_driving_direction_decides(osm, run, side, oneway, expected):
    osm.way((0, 0), (100, 0), width="10", **{f"parking__{side}": "separate"}, **oneway)
    up = 1 if side == "left" else -1
    corners = [(x, up * y) for x, y in leaning(65, 45, length=44)]
    osm.polygon(*corners, **DIAGONAL)
    assert run()(CAPACITIES) == [(expected,)]


def test_free_pieces_are_counted_one_by_one(street, run):
    """Der Baum steht zwischen zwei Plätzen: 13,5 m und 13,5 m sind je 6, nicht zusammen 12,2."""
    street.area(20, 5, 30, 5, **CROSSWISE)
    street.node((35, 6), **{"natural": "tree", "obstacle:parking": "yes"})
    assert run()(CAPACITIES) == [(6,), (6,)]


@pytest.mark.parametrize(
    ("depth", "capacity", "tags", "expected"),
    [
        (5, "10", CROSSWISE, 0),  # 3 m je Platz: breit markiert, kein Fehler
        (5, "7", CROSSWISE, 1),  # 4,3 m
        (5, "14", CROSSWISE, 0),  # 2,1 m: eng markiert
        (5, "16", CROSSWISE, 1),  # 1,9 m
        (2, "3", {}, 1),  # 10 m je Auto
        (2, "7", {}, 1),  # 4,3 m
        (5, "1", CROSSWISE, 0),  # ein einzelner Platz am Ende der Reihe
        (3.4, "6", CROSSWISE, 0),  # zu flach, das meldet schon ein anderer Hinweis
        (4.5, "7", DIAGONAL, 0),  # 4,3 m, bei 52° sind bis 5 m üblich
        (4.5, "5", DIAGONAL, 1),  # 6 m
    ],
)
def test_only_unrealistic_capacities_are_reported(street, run, depth, capacity, tags, expected):  # noqa: PLR0913, PLR0917
    """Eine Abweichung allein beweist keinen Fehler: Plätze sind verschieden breit markiert."""
    street.area(20, 5, 30, depth, capacity=capacity, **tags)
    assert run()(DIFFERS) == [(expected,)]
