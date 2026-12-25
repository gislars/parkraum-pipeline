"""Beginn der Zeitachse und Auswertung einzelner Straßenfassungen (ADR 0027)."""

import re
from datetime import date
from pathlib import Path

import pytest

from parkraum import history
from parkraum.config import DEFAULT_PARAMETERS, HistoryParameters, load_parameters
from parkraum.pipeline import _fingerprint

RULES = HistoryParameters(
    start_year=2021, rise_points=2, lead_months=6, min_years=2, side_offset_m=4
)


def months(start, *values):
    year, month = start
    return [
        (date(year + (month - 1 + i) // 12, (month - 1 + i) % 12 + 1, 1), value)
        for i, value in enumerate(values)
    ]


@pytest.mark.parametrize(
    ("rise", "begin"),
    [
        (16, 2021),  # Berlin: Mai 2022
        (17, 2021),
        (18, 2022),  # Juli 2022, ein halbes Jahr Vorlauf reicht genau bis Januar
        (22, 2022),  # Hannover: November 2022
        (25, 2022),  # Freiburg: Februar 2023
        (54, 2025),  # Juli 2025
        (66, 2025),  # Juli 2026, mindestens zwei Kalenderjahre bleiben sichtbar
        (3, 2021),
    ],
)
def test_axis_begins_half_a_year_before_the_rise(rise, begin):
    values = [5.0] * rise + [7.1] * (72 - rise)
    assert history.begin(months((2021, 1), *values), RULES) == date(begin, 1, 1)


def test_axis_never_begins_before_the_first_value():
    values = months((2023, 6), 1, 9, *[9] * 30)
    assert history.begin(values, RULES) == date(2023, 6, 1)


def test_no_rise_means_no_axis():
    assert history.begin(months((2021, 1), 5, 6, 7, 4), RULES) is None
    assert history.begin([], RULES) is None


@pytest.mark.parametrize(
    ("tags", "sides"),
    [
        ({"highway": "residential"}, ("none", "none")),
        ({"highway": "residential", "parking:both": "no"}, ("new", "new")),
        ({"highway": "residential", "parking:left:restriction": "no_parking"}, ("new", "none")),
        ({"highway": "primary", "parking:lane:left": "no_stopping"}, ("old", "none")),
        ({"highway": "service", "parking:right": "lane"}, (None, "new")),
        ({"highway": "service"}, None),
        ({"highway": "pedestrian"}, None),
        ({"highway": "footway", "parking:both": "lane"}, None),
        ({"highway": "residential", "area": "yes"}, None),
        ({}, None),
    ],
)
def test_sides_of_a_version(tags, sides):
    assert history.Rules().sides(tags) == sides


def test_road_types_match_the_import():
    """Der Import liest dieselben Straßen, seine Liste steht in style.lua."""
    style = Path(history.__file__).parent / "lua" / "style.lua"
    block = re.search(r"ROAD_TYPES = \{(.*?)\}", style.read_text(encoding="utf-8"), re.DOTALL)
    assert set(re.findall(r"(\w+) = true", block[1])) == history.ROAD_TYPES


def test_escaped_text_is_restored():
    line = "w7 v2 dV t2021-01-01T00:00:00Z Tname=A%20%%2c%B,x%3d%y=1 Nn1,n2"
    found = history.parse(line)
    assert (found.id, found.visible, found.time) == (7, True, "2021-01-01T00:00:00Z")
    assert found.tags == {"name": "A ,B", "x=y": "1"}
    assert found.refs == (1, 2)


def test_history_parameters_do_not_trigger_a_new_calculation(tmp_path):
    text = DEFAULT_PARAMETERS.read_text(encoding="utf-8")
    changed = tmp_path / "parameters.toml"
    changed.write_text(text.replace("rise_points = 2", "rise_points = 9"), encoding="utf-8")
    assert load_parameters(changed).history.rise_points == 9
    assert _fingerprint(load_parameters(changed)) == _fingerprint(load_parameters())
