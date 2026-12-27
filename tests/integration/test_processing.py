"""Fachliche Regeln, geprüft vom OSM-Tag bis zur Ausgabetabelle."""

import pytest

from tests.integration.osm import LAT, LON, METERS_PER_DEGREE_LAT, METERS_PER_DEGREE_LON

PARALLEL = {"parking__both": "lane", "parking__both__orientation": "parallel"}
SEGMENTS = "select side, length_m, capacity from api.segment order by side, id"


def lengths(rows, side):
    return sorted(round(row[1], 1) for row in rows if row[0] == side)


def test_straight_street(osm, run):
    osm.way((0, 0), (100, 0), **PARALLEL)
    query = run()
    rows = query(SEGMENTS)
    assert [row[0] for row in rows] == ["left", "right"]
    for _, length, capacity in rows:
        assert length == pytest.approx(100, abs=0.2)
        assert capacity == 19  # (100 - 4,4) / 5,2 + 1
    assert query("select count(*) from api.space") == [(38,)]


@pytest.mark.parametrize(
    ("tags", "left", "right"),
    [
        ({}, 5, 5),
        # Die OSM-Linie liegt in der Mitte der freien Fahrgasse, nicht der Fahrbahn.
        ({"left": "lane"}, 6, 4),
        ({"left": "lane", "right": "lane"}, 5, 5),
        ({"left": "lane", "right": "lane", "right:orientation": "perpendicular"}, 3.5, 6.5),
        ({"left": "half_on_kerb", "left:orientation": "parallel"}, 5.5, 4.5),
        ({"left": "street_side"}, 5, 5),
        ({"left": "on_kerb", "left:orientation": "parallel"}, 5, 5),
        ({"left": "lane", "left:width": "3"}, 6.5, 3.5),
        # Ein Taxistand belegt die Fahrbahn genauso.
        ({"left": "lane", "left:taxi": "designated"}, 6, 4),
        ({"left": "no", "left:orientation": "parallel"}, 5, 5),
    ],
)
def test_kerb_position(osm, run, tags, left, right):
    parking = {f"parking:{k}": v for k, v in tags.items()}
    osm.way((0, 0), (100, 0), width="10", oneway="yes", **parking)
    rows = run()(
        "select k.side, st_y(st_centroid(st_transform(k.geom, 25833)))"
        " - st_y(st_centroid(st_transform(r.geom, 25833)))"
        " from core.kerb_line k join osm.road r using (way_id) order by 1"
    )
    assert rows == [
        ("left", pytest.approx(left, abs=0.05)),
        ("right", pytest.approx(-right, abs=0.05)),
    ]


@pytest.mark.parametrize(
    ("tags", "offsets"),
    [
        ({"parking__right": "lane"}, (4, -4)),
        ({"parking__right": "lane", "highway": "primary"}, (5.5, -5.5)),
        ({"parking__right": "lane", "highway": "secondary"}, (5.5, -5.5)),
        ({"parking__right": "lane", "highway": "tertiary"}, (5.5, -5.5)),
        ({"parking__right": "half_on_kerb"}, (4, -4)),
        ({"parking__right": "lane", "width": "11"}, (5.5, -5.5)),
        ({"parking__right": "lane", "oneway": "yes"}, (4, -4)),
        ({"parking__right": "lane", "width": "11", "oneway": "yes"}, (4.5, -6.5)),
        ({"parking__right": "lane", "parking__right__orientation": "perpendicular"}, (1.5, -6.5)),
        ({"parking__both": "lane", "parking__right__orientation": "perpendicular"}, (2.5, -5.5)),
    ],
)
def test_kerb_is_not_shifted_by_parallel_parking_on_one_side(osm, run, tags, offsets):
    """Regina-Jonas-Straße in Berlin: Sonst springt der Bordstein, wo das Parken wechselt."""
    osm.way((0, 0), (100, 0), **{"parking__right__orientation": "parallel", **tags})
    rows = run()("select offset_m from core.kerb_line order by side")
    assert rows == [(offset,) for offset in offsets]


def test_kerb_stays_on_its_side_of_narrow_streets(osm, run):
    osm.way(
        (0, 0), (100, 0), width="4", parking__left="lane", parking__left__orientation="diagonal"
    )
    rows = run()("select side, offset_m from core.kerb_line order by 1")
    assert rows == [("left", 4.5), ("right", 0)]


@pytest.mark.parametrize(
    ("orientation", "capacity", "angle"),
    [("parallel", 1, 90), ("diagonal", 2, 144), ("perpendicular", 4, 180)],
)
def test_only_whole_vehicles_count(osm, run, orientation, capacity, angle):
    osm.way((0, 0), (9.4, 0), parking__left="lane", parking__left__orientation=orientation)
    query = run()
    assert query("select capacity from api.segment") == [(capacity,)]
    assert query("select distinct round(angle_deg::numeric) from api.space") == [(angle,)]


def test_diagonal_vehicles_stand_at_54_degrees(osm, run):
    """Zwei Fahrzeuge brauchen 4,04 m + 3,1 m, bei 45° wären es 7,48 m."""
    osm.way((0, 0), (7.3, 0), parking__left="lane", parking__left__orientation="diagonal")
    assert run()("select capacity from api.segment") == [(2,)]


def test_remnant_without_space_for_a_vehicle_is_marked(osm, run):
    """Lydia-Rabinowitsch-Straße in Berlin: 3 m zwischen zwei Zufahrten sind kein Parkplatz."""
    osm.way((0, 0), (50, 0), (57, 0), (100, 0), parking__right="lane")
    for x in (50, 57):
        osm.way((x, 0), (x, -40), highway="service", service="driveway")
    rows = run()("select length_m, capacity, is_remnant from api.segment order by st_xmin(geom)")
    assert [(capacity > 0, is_remnant) for _, capacity, is_remnant in rows] == [
        (True, False),
        (False, True),
        (True, False),
    ]
    assert rows[1][0] == pytest.approx(3, abs=0.1)


def test_short_end_of_a_longer_strip_is_no_remnant(osm, run):
    """Am Way-Wechsel gehört das kurze Stück zum Streifen nebenan, auch mit anderen Regeln."""
    osm.way((0, 0), (50, 0), parking__right="lane", parking__right__fee="no")
    osm.way((50, 0), (53, 0), parking__right="lane", parking__right__fee="yes")
    rows = run()("select capacity > 0, is_remnant from api.segment order by st_xmin(geom)")
    assert rows == [(True, False), (False, False)]


def test_side_street_clears_only_its_own_side(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, 0), (100, -80))
    rows = run()(SEGMENTS)
    assert lengths(rows, "left") == [pytest.approx(200, abs=0.3)]
    # halbe Breite 4 m + 5 m Abstand auf jeder Seite der Einmündung
    assert lengths(rows, "right") == [pytest.approx(91, abs=0.3)] * 2


def test_construction_site_only_clears_junction(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, 0), (100, -80), highway="construction", construction="residential", **PARALLEL)
    query = run()
    assert lengths(query(SEGMENTS), "right") == [pytest.approx(91, abs=0.3)] * 2
    assert query("select count(*) from api.kerb_line") == [(2,)]


@pytest.mark.parametrize("construction", ["footway", None])
def test_construction_without_road_class_is_ignored(osm, run, construction):
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    tags = {"construction": construction} if construction else {}
    osm.way((100, 0), (100, -80), highway="construction", **tags)
    assert lengths(run()(SEGMENTS), "right") == [pytest.approx(200, abs=0.3)]


def test_junction_clearance_follows_the_kerb(osm, run):
    """Bei einseitigem Parken liegt auch die Einmündung nicht mittig zur OSM-Linie."""
    osm.way((0, 0), (100, 0), (200, 0), **PARALLEL)
    osm.way((100, 0), (100, -80), width="10", oneway="yes", parking__left="lane")
    # nach Süden gezeichnet: links ist Osten, dort 6 m + 5 m, im Westen 4 m + 5 m
    assert lengths(run()(SEGMENTS), "right") == [
        pytest.approx(89, abs=0.3),
        pytest.approx(91, abs=0.3),
    ]


def test_split_way_is_not_a_junction(osm, run):
    osm.way((0, 0), (100, 0), name="A-Straße", **PARALLEL)
    osm.way((100, 0), (200, 0), name="B-Straße", **PARALLEL)
    query = run()
    assert lengths(query(SEGMENTS), "left") == [pytest.approx(100, abs=0.2)] * 2


def test_parallel_carriageway_does_not_erase_parking(osm, run):
    osm.way((0, 0), (0, 200), **PARALLEL)
    osm.way((12, 0), (12, 200))
    osm.way((0, 0), (12, 0))
    osm.way((0, 0), (-50, 0))
    total = run()("select sum(length_m) from api.segment")[0][0]
    assert total > 370


def test_driveway_uses_its_width(osm, run):
    osm.way((0, 0), (50, 0), (100, 0), **PARALLEL)
    osm.way((50, 0), (50, 30), highway="service", service="driveway")
    query = run()
    rows = query(SEGMENTS)
    assert lengths(rows, "left") == [pytest.approx(48, abs=0.2)] * 2
    assert lengths(rows, "right") == [pytest.approx(100, abs=0.2)]
    assert query("select distinct reason from core.cutout") == [("driveway",)]


@pytest.mark.parametrize(
    ("tags", "left", "right"),
    [
        ({"crossing": "zebra"}, 91, 91),
        ({"crossing": "marked"}, 96, 96),
        ({"crossing:kerb_extension": "left"}, 94, 95),
        ({"highway": "traffic_signals", "traffic_signals:direction": "forward"}, 100, 80),
    ],
)
def test_crossings(osm, run, tags, left, right):
    osm.way((0, 0), (50, 0), (100, 0), **PARALLEL)
    osm.node((50, 0), **{"highway": "crossing", **tags})
    rows = run()(SEGMENTS)
    assert sum(lengths(rows, "left")) == pytest.approx(left, abs=0.4)
    assert sum(lengths(rows, "right")) == pytest.approx(right, abs=0.4)


def test_tagged_capacity_is_distributed_exactly(osm, run):
    osm.way(
        (0, 0), (20, 0), (50, 0), (100, 0),
        parking__left="lane", parking__left__orientation="parallel", parking__left__capacity="10",
    )  # fmt: skip
    for x in (20, 50):
        osm.way((x, 0), (x, 30), highway="service")
    rows = run()("select capacity, capacity_source from api.segment order by length_m")
    assert len(rows) == 3
    assert sum(row[0] for row in rows) == 10
    assert {row[1] for row in rows} == {"tag"}


def test_status_of_each_side(osm, run):
    osm.way((0, 0), (100, 0), parking__left="separate", parking__right="no")
    osm.way((0, 200), (100, 200), parking__left="on_kerb")
    osm.way((0, 400), (100, 400), highway="service")
    query = run()
    assert query("select side, status from api.kerb_line order by way_id, side") == [
        ("left", "separate"),
        ("right", "no_parking"),
        ("left", "parking"),
        ("right", "unknown"),
    ]
    assert query("select capacity, capacity_source from api.segment") == [(None, None)]
    assert query("select side, code from api.tag_issue order by osm_id") == [
        ("left", "separate_without_area"),
        ("left", "orientation_unusable"),
    ]


def test_issues_lie_where_they_belong(osm, run):
    """Auf der gemeinten Straßenseite, sonst mitten auf der Straße, der Fläche oder am Punkt."""
    osm.way((0, 0), (100, 0), width="10", parking__left="separate")
    osm.way((0, 200), (100, 200), width="5", **PARALLEL)
    osm.area(20, 60, 30, 2)
    osm.way((0, 400), (100, 400), width="10", **PARALLEL)
    osm.node((30, 400), highway="bus_stop")
    query = run()
    origin = f"st_setsrid(st_point({osm.longitude}, {osm.latitude}), 4326)"
    assert query(
        "select code, round(x::numeric), round(y::numeric) from ("
        f"select code, st_distance({origin}::geography, geom::geography)"
        f" * sin(st_azimuth({origin}::geography, geom::geography)) as x,"
        f" st_distance({origin}::geography, geom::geography)"
        f" * cos(st_azimuth({origin}::geography, geom::geography)) as y"
        " from api.tag_issue) as found order by code"
    ) == [
        ("area_without_road", 35, 61),
        ("lane_too_narrow", 50, 200),
        ("separate_without_area", 50, 5),
        ("stop_without_side", 30, 400),
    ]


def test_implausible_capacity_is_estimated_and_reported(osm, run):
    """Fünf Ziffern sind ein Tippfehler. Früher scheiterte daran die ganze Kachel."""
    lane = {"parking__left": "lane", "parking__left__orientation": "parallel"}
    street = osm.way(
        (0, 0), (50, 0), (100, 0), width="10", parking__right="separate",
        **lane, parking__left__capacity="12000",
    )  # fmt: skip
    osm.way((50, 0), (50, 60), highway="service")  # zwei Segmente mit benachbarten Nummern
    osm.way((0, 200), (100, 200), width="10", **lane, parking__left__capacity="500")
    area = osm.area(20, -7, 30, 2, parking="street_side", orientation="parallel", capacity="501")
    query = run()
    rows = query("select capacity, capacity_source from api.segment order by capacity")
    assert {source for _, source in rows[:-1]} == {"estimated"}
    assert max(capacity for capacity, _ in rows[:-1]) < 20
    assert rows[-1] == (500, "tag")  # die Grenze selbst gilt noch
    assert query(
        "select osm_id, side, detail from api.tag_issue"
        " where code = 'capacity_unusable' order by osm_id"
    ) == [
        (street, "left", "capacity=12000 ist unplausibel hoch, Kapazität geschätzt"),
        (area, None, "capacity=501 ist unplausibel hoch, Kapazität geschätzt"),
    ]


@pytest.mark.own_import  # feste Koordinaten
def test_hairpin_at_junction(osm, run):
    """Way 10360285 in Berlin, an dem einseitige Puffer in GEOS abbrachen."""
    degrees = [
        (13.3306731, 52.4770295),
        (13.3306983, 52.4770294),
        (13.3309775, 52.4770284),
        (13.331002, 52.4770417),
        (13.3309637, 52.4770654),
        (13.3309531, 52.4770733),
        (13.3309298, 52.4770894),
        (13.3309133, 52.4771064),
        (13.3309008, 52.4771245),
        (13.3308923, 52.4771443),
        (13.330887, 52.4771641),
        (13.330884, 52.4771812),
        (13.3308857, 52.4772078),
        (13.330896, 52.4772301),
        (13.3309029, 52.4772433),
        (13.3309126, 52.4772547),
        (13.3309229, 52.4772635),
        (13.3309366, 52.4772739),
        (13.3309492, 52.4772834),
        (13.3309695, 52.4772941),
        (13.3309905, 52.4773038),
        (13.3310105, 52.4773113),
        (13.3310302, 52.477317),
        (13.3310516, 52.4773203),
        (13.3310708, 52.4773224),
        (13.3309916, 52.477345),
        (13.3309813, 52.4773479),
        (13.3306836, 52.4773482),
        (13.3305718, 52.4773483),
        (13.3305373, 52.4773483),
        (13.3304249, 52.4773484),
        (13.330237, 52.4773486),
        (13.3302233, 52.4773444),
        (13.3301609, 52.4773252),
        (13.3301818, 52.477324),
        (13.3302067, 52.4773183),
        (13.3302354, 52.4773102),
        (13.3302599, 52.4773017),
        (13.3302838, 52.4772924),
        (13.3302976, 52.4772852),
        (13.3303051, 52.4772818),
        (13.3303274, 52.4772661),
        (13.3303379, 52.4772539),
        (13.3303506, 52.4772345),
        (13.3303558, 52.4772195),
        (13.3303565, 52.477201),
        (13.330355, 52.4771787),
        (13.3303508, 52.4771582),
        (13.3303408, 52.4771343),
        (13.3303272, 52.4771158),
        (13.3303004, 52.477089),
        (13.3302847, 52.4770774),
        (13.3302799, 52.4770745),
        (13.3302352, 52.4770477),
        (13.3302518, 52.4770362),
        (13.3302579, 52.477032),
        (13.3305399, 52.4770303),
        (13.3305666, 52.4770301),
        (13.3306222, 52.4770298),
        (13.3306731, 52.4770295),
    ]
    hairpin = [
        ((lon - LON) * METERS_PER_DEGREE_LON, (lat - LAT) * METERS_PER_DEGREE_LAT)
        for lon, lat in degrees
    ]
    osm.way(*hairpin)
    for x, y in hairpin[1:-1]:
        osm.way((x, y), (x + 60, y))
    assert run()("select count(distinct way_id) from api.kerb_line") == [(len(hairpin) - 1,)]


@pytest.mark.own_import  # feste Koordinaten
def test_kerb_of_several_lines(osm, run):
    """Way 22098101 in Berlin: Der versetzte Bordstein zerfällt in mehrere Linien."""
    degrees = [
        (13.5102525, 52.5237707),
        (13.5102516, 52.5237446),
        (13.5102405, 52.5232606),
        (13.5100578, 52.5231265),
        (13.5099896, 52.5229619),
        (13.5100174, 52.5229111),
        (13.5100634, 52.5228991),
        (13.510106, 52.522888),
        (13.5102427, 52.5229312),
        (13.5102578, 52.5230324),
        (13.5102405, 52.5232606),
    ]
    points = [
        ((lon - LON) * METERS_PER_DEGREE_LON, (lat - LAT) * METERS_PER_DEGREE_LAT)
        for lon, lat in degrees
    ]
    osm.way(*points, parking__left="lane")
    query = run()
    assert query("select geometrytype(geom) from api.kerb_line where side = 'left'") == [
        ("MULTILINESTRING",)
    ]
    assert len(query(SEGMENTS)) > 1
