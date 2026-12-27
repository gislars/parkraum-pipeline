from pathlib import Path

import pytest
from lupa.lua54 import LuaRuntime

LUA_DIR = Path(__file__).parents[2] / "src" / "parkraum" / "lua"


@pytest.fixture(scope="module")
def lua():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.globals().package.path = f"{LUA_DIR}/?.lua"
    return runtime


@pytest.fixture(scope="module")
def parse(lua):
    module = lua.eval('(require("parking"))')

    def run(**tags):
        named = {key.replace("__", ":"): value for key, value in tags.items()}
        sides, issues = module.parse(lua.table_from(named))
        return (
            {side.side: dict(side.items()) for side in sides.values()},
            [issue.code for issue in issues.values()],
        )

    return run


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("5", 5),
        ("5.5", 5.5),
        ("5 m", 5),
        ("250cm", 2.5),
        ("10 ft", 3.048),
        ("0", None),
        ("-3", None),
        ("breit", None),
        ("5'6\"", None),
        (None, None),
    ],
)
def test_width_units(lua, text, expected):
    result = lua.eval('(require("units"))').to_meters(text)
    assert result == (None if expected is None else pytest.approx(expected))


def test_road_without_parking_tags_has_no_sides(parse):
    assert parse(highway="residential") == ({}, [])


def test_both_applies_to_each_side(parse):
    sides, issues = parse(
        parking__both="lane", parking__both__orientation="diagonal", parking__both__fee="yes"
    )
    assert set(sides) == {"left", "right"}
    assert sides["left"]["orientation"] == "diagonal"
    assert sides["right"]["fee"] == "yes"
    assert issues == []


def test_side_wins_over_both_and_is_reported(parse):
    sides, issues = parse(
        parking__both="lane", parking__left="no", parking__both__orientation="parallel"
    )
    assert sides["left"]["status"] == "no_parking"
    assert sides["right"]["status"] == "parking"
    assert issues == ["side_and_both"]


@pytest.mark.parametrize(
    "tags",
    [
        {"parking__both__fee": "yes", "parking__left__fee": "no"},
        {"parking__left__orientation": "diagonal"},
        {"parking__left": "lane"},
    ],
)
def test_exception_for_one_side_is_no_contradiction(parse, tags):
    sides, issues = parse(parking__both="lane", parking__both__orientation="parallel", **tags)
    assert sides["left"]["status"] == "parking"
    assert issues == []


@pytest.mark.parametrize(
    "tags", [{"parking__left__capacity": "4"}, {"parking__left__restriction": "no_stopping"}]
)
def test_orientation_without_effect_is_not_reported(parse, tags):
    sides, issues = parse(parking__left="lane", **tags)
    assert sides["left"]["orientation"] == "parallel"
    assert issues == []


@pytest.mark.parametrize("position", ["lane", "street_side"])
def test_missing_orientation_defaults_to_parallel(parse, position):
    sides, issues = parse(parking__left=position)
    assert sides["left"]["orientation"] == "parallel"
    assert issues == ["orientation_assumed"]


def test_unknown_orientation_is_not_guessed(parse):
    sides, issues = parse(parking__left="on_kerb")
    assert "orientation" not in sides["left"]
    assert issues == ["orientation_unusable"]


@pytest.mark.parametrize(
    ("tag", "value"),
    [
        ("parking__left__access", "no"),
        ("parking__left__taxi", "designated"),
        ("parking__left__restriction__taxi", "no_parking"),
        ("parking__left__restriction", "no_stopping"),
    ],
)
def test_prohibitions(parse, tag, value):
    sides, _ = parse(parking__left="lane", **{tag: value})
    assert sides["left"]["status"] == "no_parking"


def test_prohibition_counts_without_position(parse):
    sides, _ = parse(parking__left__restriction="no_parking")
    assert sides["left"]["status"] == "no_parking"


def test_loading_zone_is_still_parking_space(parse):
    sides, _ = parse(parking__left="lane", parking__left__restriction="loading_only")
    assert sides["left"]["status"] == "parking"


def test_separate_ignores_other_attributes(parse):
    sides, _ = parse(parking__left="separate", parking__left__capacity="9")
    assert sides["left"] == {
        "side": "left",
        "status": "separate",
        "position": "separate",
        "is_staggered": False,
    }


@pytest.mark.parametrize(("text", "expected"), [("12", 12), ("viele", None), ("999999", None)])
def test_capacity(parse, text, expected):
    sides, issues = parse(
        parking__left="lane", parking__left__orientation="parallel", parking__left__capacity=text
    )
    assert sides["left"].get("capacity") == expected
    assert issues == ([] if expected else ["capacity_unusable"])


def test_prohibited_strip_keeps_its_shape(parse):
    sides, _ = parse(parking__left="lane", parking__left__taxi="designated")
    assert (sides["left"]["status"], sides["left"]["orientation"]) == ("no_parking", "parallel")


def test_strip_width(parse):
    sides, _ = parse(parking__left="lane", parking__left__width="2.3 m")
    assert sides["left"]["strip_width_m"] == pytest.approx(2.3)


def test_parking_area(lua):
    parse_area = lua.eval('(require("parking")).parse_area')
    tags = {"amenity": "parking", "parking": "lane", "disabled": "private", "capacity": "viele"}
    tags["street:name"] = "Hauptstraße"
    area, issues = parse_area(lua.table_from(tags))
    assert (area.position, area.orientation, area.disabled) == ("lane", "parallel", "private")
    assert area.street_name == "Hauptstraße"
    assert [issue.code for issue in issues.values()] == ["orientation_assumed", "capacity_unusable"]
    assert parse_area(lua.table_from({**tags, "parking": "surface"}))[0] is None
    assert parse_area(lua.table_from({**tags, "amenity": "bicycle_parking"}))[0] is None


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"capacity": "3"}, {"capacity": 3}),
        ({"capacity": "6", "capacity:motorcar": "2"}, {"capacity": 2}),
        ({}, {}),
        ({"bicycle": "yes", "motorcar": "yes"}, {}),
        ({"bicycle": "designated"}, None),
        ({"motor_vehicle": "no"}, None),
        ({"access": "no"}, None),
        ({"operator:type": "private"}, {}),
        ({"brand": "ubitricity"}, None),
        ({"indoor": "yes"}, None),
        ({"amenity": "parking"}, None),
        ({"capacity": "viele"}, {}),
    ],
)
def test_charging_station(lua, tags, expected):
    module = lua.eval('(require("parking"))')
    found = module.parse_charging(lua.table_from({"amenity": "charging_station", **tags}))
    assert (None if found is None else dict(found.items())) == expected


def test_charging_stations_not_for_every_car(lua):
    module = lua.eval('(require("parking"))')
    for tags in (
        {"access": "private"},
        {"access": "customers"},
        {"motorcar": "no"},
        {"bicycle": "yes"},
        {"highway": "street_lamp"},
        {"support": "street_lamp"},
        {"operator": "ubitricity"},
        {"level": "-1"},
    ):
        found = module.parse_charging(lua.table_from({"amenity": "charging_station", **tags}))
        assert found is None, tags


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({}, (False, False)),
        ({"cycleway": "track"}, (True, True)),
        ({"cycleway:both": "separate"}, (True, True)),
        ({"cycleway:right": "track"}, (False, True)),
        ({"cycleway:both": "track", "cycleway:left": "no"}, (False, True)),
        ({"cycleway:both": "lane"}, (False, False)),
        ({"cycleway:both": "shared_lane"}, (False, False)),
        ({"cycleway:both": "no"}, (False, False)),
        # In Einbahnstraßen gibt es links niemanden, der rechts am Radweg entlangfährt.
        ({"cycleway:both": "track", "oneway": "yes"}, (False, True)),
        ({"cycleway:both": "track", "oneway": "-1"}, (True, False)),
        ({"cycleway:both": "track", "junction": "roundabout"}, (False, True)),
    ],
)
def test_cycle_tracks(lua, tags, expected):
    module = lua.eval('(require("cycleways"))')
    assert module.tracks(lua.table_from(tags)) == expected


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"highway": "track"}, True),
        ({"highway": "track", "vehicle": "no"}, False),
        ({"highway": "track", "vehicle": "no", "motor_vehicle": "agricultural"}, True),
        ({"highway": "footway", "motor_vehicle": "delivery; permit"}, True),
        ({"highway": "path", "motor_vehicle": "yes", "motorcar": "no"}, False),
        ({"highway": "path", "emergency": "no"}, False),
        ({"highway": "footway", "emergency": "yes", "area": "yes"}, False),
        ({"highway": "residential", "emergency": "yes"}, False),
        ({"emergency": "yes"}, False),
    ],
)
def test_entry_for_vehicles(lua, tags, expected):
    assert lua.eval('(require("entries"))').is_entry(lua.table_from(tags)) == expected
