"""Eingeteilte Parkregeln von den OSM-Tags bis zu den Views (ADR 0014)."""

import pytest

CONDITIONS = (
    "select management, restrictions, restrictions_temporary, access_type"
    " from api.segment order by area_id nulls first"
)


def test_conditions_of_street_and_area(osm, run):
    osm.way(
        (0, 0), (100, 0), width="10", parking__right="lane", parking__left="separate",
        parking__right__fee="yes", parking__right__zone="12",
        parking__right__restriction__conditional="no_stopping @ (Mo-Fr 07:00-17:00)",
        parking__right__maxstay__conditional="2 hours @ (Sa)",
    )  # fmt: skip
    osm.area(20, 5, 30, 2, fee="no", access="no", disabled="designated", restriction="loading_only")
    query = run()
    assert query(CONDITIONS) == [
        ("mixed", [], ["time_limited", "no_stopping"], "public"),
        ("free", ["loading", "disabled"], [], "public"),
    ]
    assert query("select maxstay_conditional from api.segment where area_id is null") == [
        ("2 hours @ (Sa)",)
    ]
    assert query(
        "select condition_class, parking_access_type from processing.parking_segments order by side"
    ) == [
        (["free", "loading", "disabled"], "public"),
        (["mixed", "time_limited", "no_stopping"], "public"),
    ]


def test_old_condition_class_has_no_unknown_and_no_duplicates(osm, run):
    osm.way(
        (0, 0), (100, 0), parking__left="lane", parking__left__restriction="loading_only",
        parking__left__restriction__conditional="loading_only @ (Sa); no_parking @ (Su)",
    )  # fmt: skip
    query = run()
    assert query("select condition_class from processing.parking_segments where side = 'left'") == [
        (["loading", "no_parking"],)
    ]


@pytest.mark.parametrize(
    ("tag", "value", "segments"),
    [
        ("motorcar", "designated", 1),
        ("disabled", "private", 1),
        ("car_sharing", "designated", 1),
        ("bus", "designated", 0),
        ("taxi", "designated", 0),
    ],
)
def test_parking_only_for_some_cars_is_no_prohibition(osm, run, tag, value, segments):
    """access=no mit motorcar=designated heißt: nur Pkw (#86)."""
    osm.way((0, 0), (100, 0), parking__left="lane", parking__left__access="no",
            **{f"parking__left__{tag}": value})  # fmt: skip
    assert run()("select count(*) from api.segment") == [(segments,)]
