"""Eingeteilte Parkregeln von den OSM-Tags bis zu den Views (ADR 0014)."""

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


def test_parking_only_for_some_cars_is_no_prohibition(osm, run):
    """access=no mit motorcar=designated heißt: nur Pkw (#86)."""
    tags = {
        "motorcar": "designated",
        "disabled": "private",
        "car_sharing": "designated",
        "bus": "designated",
        "taxi": "designated",
    }
    streets = [
        osm.way((0, y), (100, y), parking__left="lane", parking__left__access="no",
                **{f"parking__left__{tag}": value})
        for y, (tag, value) in zip(range(0, 500, 100), tags.items(), strict=True)
    ]  # fmt: skip
    found = run()("select way_id from api.segment order by way_id")
    assert found == [(way,) for way in streets[:3]]


def test_area_closed_to_cars_is_reserved(osm, run):
    """Nur für Einsatzfahrzeuge oder Busse: weder kostenlos noch unbekannt."""
    osm.way((0, 0), (300, 0), width="10", parking__right="separate", parking__left="separate")
    cars = osm.area(20, 5, 30, 2, access="no", motorcar="designated", fee="no")
    emergency = osm.area(120, 5, 30, 2, access="no", emergency="designated")
    bus = osm.area(220, 5, 30, 2, access="no", bus="designated", fee="no")
    found = run()("select area_id, parking_rule from api.segment order by area_id")
    assert sorted(found) == sorted([(cars, "free"), (emergency, "reserved"), (bus, "reserved")])


def test_customer_parking_with_time_limit_is_reserved(osm, run):
    osm.way(
        (0, 0), (100, 0), parking__both="lane", parking__both__fee="no",
        parking__both__maxstay="2 hours", parking__left__access="customers",
    )  # fmt: skip
    found = run()("select side, parking_rule from api.segment order by side")
    assert found == [("left", "reserved"), ("right", "free")]
