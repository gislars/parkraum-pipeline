"""Einteilung der Parkregeln in Klassen (ADR 0014)."""

from pathlib import Path

import pytest
from lupa.lua54 import LuaRuntime

LUA_DIR = Path(__file__).parents[2] / "src" / "parkraum" / "lua"


@pytest.fixture(scope="module")
def classify():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.globals().package.path = f"{LUA_DIR}/?.lua"
    module = runtime.eval('(require("conditions"))')

    def run(operator=None, **tags):
        named = {key.replace("__", ":"): value for key, value in tags.items()}
        found = dict(module.classify(named.get, operator).items())
        for name in ("restrictions", "restrictions_temporary"):
            found[name] = list(found[name].values())
        return found

    return run


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"fee": "no"}, "free"),
        ({}, "unknown"),
        ({"fee": "yes"}, "paid"),
        ({"fee": "yes", "zone": "12"}, "mixed"),
        ({"fee": "yes", "zone": "no"}, "paid"),
        ({"fee": "yes", "fee__conditional": "no @ (Mo-Fr 20:00-08:00)", "zone": "1"}, "mixed"),
        ({"fee": "no", "fee__conditional": "yes @ (Mo-Fr 08:00-18:00)"}, "paid"),
        ({"fee": "no", "fee__conditional": "no @ (Su)"}, "free"),
        ({"zone": "12", "access": "private"}, "residents"),
        ({"fee": "no", "zone": "12", "private": "residents"}, "residents"),
        # Eine Zone allein sagt nicht, ob etwas kostet.
        ({"zone": "12"}, "unknown"),
        ({"fee": "no", "zone": "12"}, "unknown"),
    ],
)
def test_management(classify, tags, expected):
    assert classify(**tags)["management"] == expected


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({}, []),
        ({"restriction": "loading_only"}, ["loading"]),
        ({"restriction": "charging_only", "maxstay": "4 hours"}, ["charging", "time_limited"]),
        ({"restriction": "no_stopping;no_parking"}, ["no_parking", "no_stopping"]),
        ({"restriction": "yes"}, []),
        ({"maxstay": "unlimited"}, []),
        ({"access": "no", "disabled": "designated"}, ["disabled"]),
        ({"access": "yes", "disabled": "yes"}, []),
        ({"access": "no", "disabled": "private"}, ["disabled_private"]),
        ({"parking_space": "disabled"}, ["disabled"]),
        ({"parking_space": "disabled", "disabled": "private"}, ["disabled_private"]),
        ({"parking_space": "charging", "access": "customers"}, ["charging"]),
        ({"parking_space": "normal"}, []),
        ({"access": "no", "car_sharing": "designated"}, ["car_sharing"]),
        ({"access": "no", "taxi": "designated"}, ["taxi"]),
        ({"access": "no", "motorcar": "designated"}, ["vehicle_restriction"]),
        ({"access": "no", "motorcar": "yes", "bus": "yes"}, ["vehicle_restriction"]),
        # Ohne Freigabe für Pkw steht der Platz nicht allen offen.
        (
            {"access": "no", "emergency": "designated"},
            ["vehicle_restriction", "access_restriction"],
        ),
        (
            {"access": "no", "bus": "designated", "maxstay": "2 hours"},
            ["time_limited", "vehicle_restriction", "access_restriction"],
        ),
        (
            {"access": "no", "bus": "yes", "disabled": "designated"},
            ["disabled", "vehicle_restriction"],
        ),
        ({"access": "yes", "motorcar": "designated"}, []),
        ({"access": "customers"}, ["access_restriction"]),
        ({"access": "private"}, ["access_restriction"]),
        # Die Höchstparkdauer sagt nicht, für wen der Platz gedacht ist.
        ({"access": "customers", "maxstay": "2 hours"}, ["time_limited", "access_restriction"]),
        ({"access": "yes", "maxstay": "2 hours"}, ["time_limited"]),
        ({"access": "private", "zone": "12"}, []),
        ({"access": "destination"}, []),
    ],
)
def test_permanent_restrictions(classify, tags, expected):
    found = classify(**tags)
    assert (found["restrictions"], found["restrictions_temporary"]) == (expected, [])


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"restriction__conditional": "no_stopping @ (Mo-Fr 07:00-17:00)"}, ["no_stopping"]),
        (
            {"restriction__conditional": "loading_only @ (08:00-12:00); no_parking @ (Sa)"},
            ["loading", "no_parking"],
        ),
        ({"restriction__conditional": "loading_only (Mo-Fr 09:00-18:00)"}, ["loading"]),
        ({"restriction": "no_stopping @ (Mo-Fr 07:00-18:00)"}, ["no_stopping"]),
        ({"maxstay__conditional": "2 hours @ (Mo-Fr 09:00-18:00)"}, ["time_limited"]),
        ({"maxstay__conditional": "unlimited @ (Su); 1 hour @ (Mo)"}, ["time_limited"]),
        ({"maxstay__conditional": "unlimited @ (Mo 08:00-10:00)"}, []),
        ({"maxstay": "1 hour @ (Mo-Fr 07:00-17:00)"}, ["time_limited"]),
        ({"taxi__conditional": "designated @ (22:00-06:00)"}, ["taxi"]),
        (
            {
                "access__conditional": "no @ (08:00-18:00)",
                "disabled__conditional": "designated @ (08:00-18:00)",
            },
            ["disabled"],
        ),
        (
            {
                "access__conditional": "no @ (08:00-18:00)",
                "motorcar__conditional": "yes @ (08:00-18:00)",
            },
            ["vehicle_restriction"],
        ),
        ({"access__conditional": "no @ (08:00-18:00)"}, ["access_restriction"]),
        ({"access__conditional": "yes @ (08:00-18:00)"}, []),
        ({"access__conditional": "private @ (Sa)", "zone": "12"}, []),
    ],
)
def test_temporary_restrictions(classify, tags, expected):
    found = classify(**tags)
    assert (found["restrictions"], found["restrictions_temporary"]) == ([], expected)


@pytest.mark.parametrize(
    ("tags", "operator", "expected"),
    [
        ({}, None, "public"),
        ({}, "private", "other"),
        ({"access": "yes"}, "private", "public"),
        ({"access": "yes", "private": "residents"}, None, "public"),
        ({"access": "customers"}, None, "customers"),
        ({"access": "no", "motorcar": "customers"}, None, "customers"),
        ({"access": "private"}, None, "private"),
        ({"access": "private", "private": "residents"}, None, "residents"),
        ({"access": "private", "private": "employees"}, None, "employees"),
        ({"access": "private", "private": "commercial"}, None, "commercial"),
        ({"access": "private", "private": "doctors"}, None, "private"),
        ({"access": "no", "motorcar": "designated"}, None, "public"),
        ({"access": "no", "disabled": "designated"}, None, "public"),
        ({"access": "no", "disabled": "private"}, None, "public"),
        ({"access": "no"}, None, "other"),
        ({"access": "permit"}, None, "other"),
    ],
)
def test_access_type(classify, tags, operator, expected):
    assert classify(operator, **tags)["access_type"] == expected
