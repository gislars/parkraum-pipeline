"""Bordstein, wo sich eine Straße in zwei Richtungsfahrbahnen teilt (ADR 0032)."""

import pytest

BOTH = {"parking__both": "lane", "parking__both__orientation": "parallel"}
# Lage und Richtung jedes Streifens zwischen x = 100 und dem Ende der schrägen Stücke
BESIDE = """
    select
        round((st_y(st_startpoint(m.geom)) - middle.y)::numeric, 1)::float,
        round((st_y(st_endpoint(m.geom)) - middle.y)::numeric, 1)::float
    from (select st_transform(geom, 25833) as geom from api.segment) as m
    cross join (
        select st_x(st_endpoint(g)) as x, st_y(st_endpoint(g)) as y
        from (select st_transform(geom, 25833) as g from osm.road
              where oneway is null order by way_id limit 1) as whole
    ) as middle
    where st_x(st_centroid(m.geom)) between middle.x and middle.x + 12
    order by 1"""


def fork(osm, *, north, south, is_split=False, oneway="yes", **tags):
    """Zweirichtungsstraße bis x = 100, dahinter je Richtung eine Fahrbahn."""
    osm.way((0, 0), (100, 0), name="Hermannstraße", **BOTH, **tags)
    side = "left" if oneway == "-1" else "right"
    parking = {f"parking__{side}": "lane", f"parking__{side}__orientation": "parallel"}
    for line in ([(100, 0), *south], [*reversed(north), (100, 0)]):
        points = list(reversed(line)) if oneway == "-1" else line
        parts = [points]
        if is_split:
            parts = [points[i : i + 2] for i in range(len(points) - 1)]
        for part in parts:
            osm.way(*part, name="Hermannstraße", oneway=oneway, **parking)


@pytest.mark.parametrize("oneway", ["yes", "-1"])
@pytest.mark.parametrize("is_split", [False, True])
def test_kerb_continues_straight_at_a_split(osm, run, is_split, oneway):
    """Nur die OSM-Linie knickt zur Seite, der Bordstein nicht."""
    fork(
        osm,
        north=[(112, 5), (200, 5)],
        south=[(112, -5), (200, -5)],
        is_split=is_split,
        oneway=oneway,
    )
    assert run()(BESIDE) == [(-5.5, -5.5), (5.5, 5.5)]


def test_kerb_stays_straight_around_a_traffic_island(osm, run):
    """Beide Fahrbahnen laufen ohne gerades Stück wieder zusammen."""
    fork(osm, north=[(106, 3), (112, 0)], south=[(106, -3), (112, 0)])
    osm.way((112, 0), (200, 0), name="Hermannstraße", **BOTH)
    assert run()(BESIDE) == [(-5.5, -5.5), (5.5, 5.5)]


def test_street_that_really_widens_keeps_its_kerb(osm, run):
    """Liegt die Fahrbahn hinter der Teilung neben der bisherigen, weitet sich die Straße."""
    fork(osm, north=[(112, 9), (200, 9)], south=[(112, -9), (200, -9)], is_split=True)
    rows = run()(BESIDE)
    assert len(rows) == 2
    assert all(abs(start - end) > 5 for start, end in rows)


def test_area_beside_the_straight_piece_is_kept(osm, run):
    """Friedenstraße in Berlin: Dort hat der Bordstein zwei Stücke, das längere liegt daneben."""
    fork(osm, north=[(112, 5), (200, 5)], south=[(112, -5), (200, -5)])
    area = osm.area(103, -5.5, 6, 2, parking="lane")
    rows = run()(f"select length_m from api.segment where area_id = {area}")
    assert rows == [(pytest.approx(6, abs=0.1),)]
