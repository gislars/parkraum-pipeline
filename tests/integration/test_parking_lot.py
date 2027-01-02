"""Parkplätze, Garagen und Stellplätze abseits der Straße (ADR 0015)."""

import pytest

LOTS = "select kind, capacity, capacity_source from api.parking_lot order by osm_id"


def lot(osm, *rectangle, **tags):
    return osm.area(*rectangle, **{"parking": "surface", **tags})


def building(osm, *rectangle, **tags):
    return osm.way(*corners(*rectangle), highway="", **tags)


def corners(x, y, length, depth):
    return (x, y), (x + length, y), (x + length, y + depth), (x, y + depth), (x, y)


@pytest.mark.parametrize(
    ("size", "tags", "expected"),
    [
        ((15, 10), {}, ("surface", 10, "estimated")),
        ((30, 10), {}, ("surface", 12, "estimated")),
        ((50, 20), {}, ("surface", 35, "estimated")),
        ((2, 2), {}, ("surface", 1, "estimated")),
        ((50, 20), {"capacity": "44"}, ("surface", 44, "tag")),
        ((50, 20), {"capacity": "viele"}, ("surface", 35, "estimated")),
        ((50, 20), {"parking": "yes"}, ("surface", 35, "estimated")),
        ((50, 20), {"parking": "rooftop"}, ("rooftop", 35, "estimated")),
        ((50, 20), {"parking": "underground"}, ("underground", 31, "estimated")),
        ((50, 20), {"parking": "multi-storey"}, ("multi_storey", 35, "estimated")),
        (
            (50, 20),
            {"parking": "multi-storey", "building:levels": "4"},
            ("multi_storey", 141, "estimated"),
        ),
        # Etagen eines Hauses über der Tiefgarage zählen nicht.
        (
            (50, 20),
            {"parking": "underground", "building:levels": "4"},
            ("underground", 31, "estimated"),
        ),
    ],
)
def test_capacity_by_kind_and_size(osm, run, size, tags, expected):
    lot(osm, 0, 50, *size, **tags)
    assert run()(LOTS) == [expected]


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"building": "garage"}, ("garage", 3, "estimated")),
        ({"building": "garages"}, ("garage", 3, "estimated")),
        ({"building": "carport"}, ("carport", 4, "estimated")),
        ({"building": "carport", "capacity": "2"}, ("carport", 2, "tag")),
        ({"building": "parking"}, ("multi_storey", 2, "estimated")),
    ],
)
def test_buildings(osm, run, tags, expected):
    building(osm, 0, 50, 10, 6, **tags)
    assert run()(LOTS) == [expected]


def test_street_parking_and_other_buildings_do_not_count(osm, run):
    osm.way((0, 0), (100, 0), width="10", parking__left="separate")
    osm.area(20, 5, 30, 2)
    building(osm, 0, 50, 10, 6, building="house")
    query = run()
    assert query(LOTS) == []
    assert query("select sum(capacity) from api.segment") == [(5,)]


def test_mapped_spaces_replace_the_estimate(osm, run):
    lot(osm, 0, 50, 20, 10)
    for x in range(0, 18, 3):
        lot(osm, x, 50, 2.5, 5, amenity="parking_space")
    lot(osm, 18, 50, 1, 5, amenity="parking_space", capacity="2")
    assert run()(LOTS) == [("surface", 8, "spaces")]


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"est_capacity": "50"}, (50, "tag_estimated")),
        ({"est_capacity": "50", "capacity": "44"}, (44, "tag")),
        ({"est_capacity": "etwa 50"}, (35, "estimated")),
    ],
)
def test_estimate_of_a_mapper_counts_without_capacity(osm, run, tags, expected):
    lot(osm, 0, 50, 50, 20, **tags)
    osm.node((0, 90), amenity="parking", parking="underground", est_capacity="30")
    query = run()
    assert query(LOTS)[::-1] == [("underground", 30, "tag_estimated"), ("surface", *expected)]


def test_mapped_spaces_and_strips_go_before_the_estimate_of_a_mapper(osm, run):
    lot(osm, 0, 50, 20, 10, est_capacity="20")
    lot(osm, 0, 50, 18, 5, amenity="parking_space", capacity="7")
    lot(osm, 0, 150, 100, 20, est_capacity="90")
    aisle = {"highway": "service", "width": "5", "parking__both": "lane"}
    osm.way((0, 160), (100, 160), **aisle, parking__both__orientation="perpendicular")
    query = run()
    street = query("select sum(capacity)::integer from api.segment")[0][0]
    assert query(LOTS) == [("surface", 7, "spaces"), ("surface", 90 - street, "tag_estimated")]


def test_few_mapped_spaces_do_not_replace_the_estimate(osm, run):
    lot(osm, 0, 50, 50, 20)
    lot(osm, 0, 50, 3.5, 5, amenity="parking_space", disabled="designated")
    assert run()(LOTS) == [("surface", 35, "estimated")]


def test_single_spaces_count_outside_of_lots_only(osm, run):
    osm.way((0, 0), (100, 0), width="10", parking__left="separate")
    osm.area(20, 5, 30, 2)
    osm.node((30, 6), amenity="parking_space")
    osm.node((30, 60), amenity="parking_space")
    lot(osm, 60, 60, 5, 5, amenity="parking_space", capacity="2")
    assert sorted(run()(LOTS)) == [("space", 1, "spaces"), ("space", 2, "tag")]


def test_space_in_a_street_area_far_from_any_street_is_not_counted(osm, run):
    osm.area(20, 500, 30, 5)
    osm.node((30, 502), amenity="parking_space")
    assert run()(LOTS) == []


def test_same_lot_mapped_twice_counts_once(osm, run):
    larger = lot(osm, 0, 50, 50, 20)
    lot(osm, 1, 51, 40, 18)
    osm.node((10, 60), amenity="parking", parking="surface")
    # Unter dem Parkplatz liegt eine Tiefgarage, sie zählt zusätzlich.
    garage = lot(osm, 0, 50, 50, 21, parking="underground")
    assert run()("select osm_id from api.parking_lot order by osm_id") == [(larger,), (garage,)]


@pytest.mark.parametrize(
    ("depth", "tags", "expected"),
    [
        # Way 521054388 in Berlin: Das Dach deckt nur einen Teil der Parkfläche ab.
        (4, {}, []),
        (4, {"capacity": "6"}, []),
        # Nur die Kante des Dachs ragt über die Fläche.
        (1, {}, [("carport", 4, "tag")]),
        # Solche Parkflächen zählen nicht, dann bleiben die Stellplätze unter dem Dach.
        (4, {"access": "private"}, [("carport", 4, "tag")]),
    ],
)
def test_carport_above_a_street_area_counts_once(osm, run, depth, tags, expected):
    osm.way((0, 0), (100, 0), width="6", parking__left="separate")
    osm.area(20, 4, 16, 5, orientation="perpendicular", **tags)
    building(osm, 22, 9 - depth, 11, 5, building="carport", capacity="4")
    assert run()(LOTS) == expected


def test_garage_beside_a_street_area_still_counts(osm, run):
    osm.way((0, 0), (100, 0), width="6", parking__left="separate")
    osm.area(20, 4, 16, 5, orientation="perpendicular")
    building(osm, 22, 5, 11, 4, building="garages", capacity="4")
    assert run()(LOTS) == [("garage", 4, "tag")]


def test_neighbouring_lots_both_count(osm, run):
    lot(osm, 0, 50, 50, 20)
    lot(osm, 45, 50, 50, 20)
    assert len(run()(LOTS)) == 2


def test_strips_on_the_lot_reduce_the_estimate(osm, run):
    lot(osm, 0, 50, 100, 20)
    osm.way(
        (0, 60),
        (100, 60),
        highway="service",
        width="5",
        parking__both="lane",
        parking__both__orientation="perpendicular",
    )
    query = run()
    street = query("select sum(capacity)::integer from api.segment")[0][0]
    assert street > 20
    assert query(LOTS) == [("surface", max(71 - street, 0), "estimated")]


def test_tagged_capacity_is_not_reduced(osm, run):
    lot(osm, 0, 50, 100, 20, capacity="50")
    osm.way((0, 60), (100, 60), highway="service", parking__both="lane")
    assert run()(LOTS) == [("surface", 50, "tag")]


def test_parking_beside_an_aisle_of_a_recorded_lot_is_reported(osm, run):
    """Netto-Parkplatz an der Cyclopstraße in Berlin: dieselben Plätze sind doppelt erfasst."""
    aisle = {
        "highway": "service",
        "parking__both": "on_kerb",
        "parking__both__orientation": "perpendicular",
    }
    lot(osm, 0, 0, 60, 20, capacity="40")
    with_capacity = osm.way((0, 10), (60, 10), **aisle)
    lot(osm, 0, 100, 60, 20)
    with_spaces = osm.way((0, 110), (60, 110), **aisle)
    lot(osm, 10, 113, 40, 5, amenity="parking_space", capacity="16")
    # Die einzelnen Stellplätze liegen nur an einem kleinen Teil der Seite.
    lot(osm, 0, 400, 60, 20)
    osm.way((0, 410), (60, 410), **aisle)
    lot(osm, 20, 413, 20, 5, amenity="parking_space", capacity="8")
    # Nur geschätzt: Hier sind die Tags am Weg die genauere Angabe.
    lot(osm, 0, 200, 60, 20)
    osm.way((0, 210), (60, 210), **aisle)
    # Neben dem Parkplatz, ohne Parken oder eine richtige Straße
    osm.way((0, -10), (60, -10), **aisle)
    lot(osm, 0, 300, 60, 20, capacity="40")
    osm.way((0, 306), (60, 306), highway="service", parking__both="no")
    osm.way((0, 314), (60, 314), **{**aisle, "highway": "residential"})
    query = "select osm_id, side from api.tag_issue where code = 'parking_on_lot' order by 1, 2"
    assert run()(query) == [
        (with_capacity, "left"),
        (with_capacity, "right"),
        (with_spaces, "left"),
    ]


def test_point_without_capacity_stays_open(osm, run):
    osm.node((0, 50), amenity="parking", parking="underground")
    osm.node((0, 90), amenity="parking", parking="multi-storey", capacity="120")
    assert run()(LOTS) == [("underground", None, None), ("multi_storey", 120, "tag")]


def test_access_is_not_public_by_default(osm, run):
    lot(osm, 0, 50, 50, 20)
    lot(osm, 0, 150, 50, 20, access="yes", fee="yes")
    lot(osm, 0, 250, 50, 20, access="customers")
    rows = run()("select access_type, management from api.parking_lot order by osm_id")
    assert rows == [("other", "unknown"), ("public", "paid"), ("customers", "unknown")]


def test_entrances_are_listed_but_not_counted(osm, run):
    osm.node(
        (0, 50), amenity="parking_entrance", parking="underground", access="private", capacity="30"
    )
    osm.node((0, 90), amenity="parking_entrance")
    query = run()
    assert query(LOTS) == []
    assert query(
        "select kind, capacity_tagged, access_type from api.parking_entrance order by id"
    ) == [("underground", 30, "private"), (None, None, "other")]
