"""Hindernisse im Parkstreifen: was zählt, wie groß die Lücke ist und wo sie liegt (ADR 0012)."""

import pytest

SUMS = "select side, sum(length_m) from api.segment group by side order by side"
# Bordstein bei y = 5,5 und -5,5
BOTH = {"width": "11", "parking__both": "lane", "parking__both__orientation": "parallel"}
TREE = {"natural": "tree", "obstacle:parking": "yes"}


def near(value):
    return pytest.approx(value, abs=0.15)


def street(osm, **tags):
    return osm.way((0, 0), (100, 0), **{**BOTH, **tags})


def outline(osm, x, y, length, depth, **tags):
    """Rechteck, das kein Parkplatz ist."""
    return osm.area(x, y, length, depth, **{"amenity": "", "parking": "", **tags})


@pytest.mark.parametrize(
    ("tags", "gap"),
    [
        ({"natural": "tree"}, 3),
        ({"barrier": "bollard"}, 0.6),
        ({"barrier": "collision_protection"}, 0.6),
        ({"highway": "street_lamp"}, 0.8),
        ({"man_made": "street_cabinet"}, 3),
        ({"amenity": "recycling"}, 10),
        ({"man_made": "manhole"}, 1),
    ],
)
def test_marked_points(osm, run, tags, gap):
    street(osm)
    osm.node((50, -6), **tags, **{"obstacle:parking": "yes"})
    assert run()(SUMS) == [("left", near(100)), ("right", near(100 - gap))]


def test_without_the_tag_nothing_happens(osm, run):
    street(osm)
    harmless = [
        {"natural": "tree"},
        {"barrier": "bollard"},
        {"amenity": "loading_ramp", "obstacle:parking": "no"},
        {"amenity": "bicycle_parking"},
        {"amenity": "bicycle_parking", "bicycle_parking:position": "sidewalk"},
        {"amenity": "mobility_hub"},
        {"amenity": "mobility_hub", "position": "sidewalk"},
    ]
    for number, tags in enumerate(harmless, start=1):
        osm.node((number * 12, -5.5), **tags)
    assert run()(SUMS) == [("left", near(100)), ("right", near(100))]


@pytest.mark.parametrize(
    ("tags", "gap"),
    [
        ({}, 1.6),
        ({"capacity": "8"}, 6.4),
        ({"capacity": "7"}, 6.4),
        ({"capacity": "60"}, 8),
    ],
)
def test_bicycle_stands_need_their_width(osm, run, tags, gap):
    street(osm)
    position = {"bicycle_parking:position": "lane;sidewalk"}
    osm.node((50, -5.5), amenity="bicycle_parking", **position, **tags)
    assert run()(SUMS) == [("left", near(100)), ("right", near(100 - gap))]


def test_loading_ramp_needs_no_tag(osm, run):
    street(osm)
    osm.node((50, -9.5), amenity="loading_ramp")
    assert run()(SUMS) == [("left", near(100)), ("right", near(97.2))]


def test_areas_count_with_their_own_length(osm, run):
    areas = [
        {"area:highway": "prohibited"},
        {"leisure": "parklet"},
        {"leisure": "outdoor_seating", "outdoor_seating": "parklet"},
        {"amenity": "motorcycle_parking", "parking": "lane"},
        {"amenity": "small_electric_vehicle_parking", "position": "street_side"},
        {"amenity": "bicycle_rental", "bicycle_rental:position": "kerb_extension"},
        {"amenity": "mobility_hub", "position": "lane"},
        {"amenity": "mobility_hub", "position": "street_side"},
        {"natural": "shrubbery", "obstacle:parking": "yes"},
    ]
    streets = {}
    for number, tags in enumerate(areas):
        y = number * 60
        streets[osm.way((0, y), (100, y), **BOTH)] = tags
        outline(osm, 40, y - 7, 10, 2, **tags)
    query = run()
    sums = "select way_id, sum(length_m) from api.segment where side = '{}' group by 1"
    assert dict(query(sums.format("right"))) == {way: near(89.4) for way in streets}
    assert dict(query(sums.format("left"))) == {way: near(100) for way in streets}


def test_mobility_hub_as_a_point(osm, run):
    street(osm)
    osm.node((50, -6), amenity="mobility_hub", position="lane")
    assert run()(SUMS) == [("left", near(100)), ("right", near(90))]


def test_bollards_around_a_mobility_hub_change_nothing(osm, run):
    """Abgesperrt ist die ganze Fläche, auch zwischen den Pollern."""
    street(osm)
    outline(osm, 40, -5.5, 10, 2, amenity="mobility_hub", position="lane")
    for x in (40, 45, 50):
        osm.node((x, -3.5), barrier="bollard")
    assert run()(SUMS) == [("left", near(100)), ("right", near(89.4))]


def test_line_counts_with_its_own_length(osm, run):
    street(osm)
    osm.way((40, -6), (50, -6), highway="", barrier="fence", obstacle__parking="yes")
    assert run()(SUMS) == [("left", near(100)), ("right", near(89.4))]


@pytest.mark.parametrize(("distance", "gap"), [(4.5, 3), (5.5, 0)])
def test_marked_tree_behind_the_kerb_is_moved_to_it(osm, run, distance, gap):
    street(osm)
    osm.node((50, -5.5 - distance), **TREE)
    assert run()(SUMS) == [("left", near(100)), ("right", near(100 - gap))]


@pytest.mark.parametrize(("distance", "gap"), [(2.5, 1.6), (3.5, 0)])
def test_unmarked_stand_must_be_closer(osm, run, distance, gap):
    street(osm)
    tags = {"amenity": "bicycle_parking", "position": "lane"}
    osm.node((50, -5.5 - distance), **tags)
    assert run()(SUMS) == [("left", near(100)), ("right", near(100 - gap))]


def test_obstacle_never_jumps_across_the_road(osm, run):
    """Rechts ist Parken verboten, links läge der Bordstein in Reichweite."""
    osm.way((0, 0), (100, 0), width="4", parking__left="lane", parking__right="no")
    osm.node((50, -1), **TREE)
    assert run()(SUMS) == [("left", near(100))]


@pytest.mark.parametrize("is_reversed", [False, True])
def test_obstacle_reaches_into_the_next_way(osm, run, is_reversed):
    osm.way((0, 0), (45, 0), **BOTH)
    points = [(45, 0), (100, 0)]
    osm.way(*(reversed(points) if is_reversed else points), **BOTH)
    outline(osm, 40, -7, 10, 2, **{"area:highway": "prohibited"})
    assert run()(
        f"select st_y(st_centroid(geom)) > {osm.latitude}, sum(length_m) from api.segment"
        " group by 1 order by 1"
    ) == [(False, near(89.4)), (True, near(100))]


@pytest.mark.own_import  # rechnet zweimal
def test_obstacle_at_the_start_of_a_ring(osm, run):
    """Hinter Anfang und Ende desselben Ways darf nicht der ganze Ring gesperrt sein."""
    corners = [(0, 0), (60, 0), (60, 60), (0, 60), (-60, 60), (-60, 0), (0, 0)]
    osm.way(*corners, parking__right="lane")
    query_before = run()(SUMS)
    outline(osm, -5, -7, 10, 2, **{"area:highway": "prohibited"})
    [(_, before)], [(_, after)] = query_before, run()(SUMS)
    assert before - after == near(10.6)


def test_capacity_tag_stays(osm, run):
    street(osm, parking__right__capacity="7")
    osm.node((50, -6), **TREE)
    assert run()("select sum(capacity), count(*) from api.segment where side = 'right'") == [(7, 2)]


def test_only_obstacles_inside_a_parking_area_divide_it(osm, run):
    osm.way((0, 0), (100, 0), parking__right="separate")
    osm.area(10, -8, 80, 2, capacity="12")
    osm.node((50, -7), **TREE)
    osm.node((30, -8.5), **TREE)  # dahinter
    assert run()("select sum(length_m), sum(capacity), count(*) from api.segment") == [
        (near(77), 12, 2)
    ]


def test_obstacle_in_an_area_leaves_the_road_alone(osm, run):
    osm.way((0, 0), (50, 0), parking__right="separate")
    osm.way((50, 0), (100, 0), parking__right="lane")
    osm.area(10, -8, 39, 2)
    osm.node((48, -7), **TREE)
    assert run()("select sum(length_m) from api.segment where area_id is null") == [(near(50),)]
