"""Jede Prüfabfrage und jeder Ausstanzgrund muss nachweislich wirken.

Die Python-Abdeckung sieht SQL nicht. Kommt dort eine Prüfung oder ein Grund ohne
Eintrag in diesen Listen hinzu, schlagen die Tests fehl.
"""

import re

import pytest

from parkraum import pipeline
from parkraum.config import GENERAL_KEYS, load_parameters
from parkraum.database import SQL_DIR

# Ein Fehler, den genau diese Prüfung finden muss.
BREAK = {
    "capacity_matches_spaces": "delete from space where id = (select min(id) from space)",
    "segments_outside_cutouts": (
        "insert into cutout (strip_id, reason, geom)"
        " select strip_id, 'junction', st_buffer(geom, 1) from segment limit 1"
    ),
    "tagged_capacity_preserved": "update strip set capacity_tagged = 99",
}


def by_side_street(osm):
    osm.way((50, 0), (50, 50))


def by_driveway(osm):
    osm.way((50, 0), (50, 50), highway="service", service="driveway")


def by_crossing(osm):
    osm.node((50, 0), highway="crossing", crossing="zebra")


def by_parking_area(osm):
    osm.area(30, 5, 40, 2)


def by_stop(osm):
    osm.node((50, -7), highway="bus_stop")


def by_obstacle(osm):
    osm.node((50, -5), natural="tree", **{"obstacle:parking": "yes"})


def by_turning_circle(osm):
    osm.node((100, 0), highway="turning_circle")


def by_area_shape(osm):
    corners = (30, 5), (70, 5), (70, 9.5), (52, 9.5), (52, 7), (48, 7), (48, 9.5), (30, 9.5)
    osm.polygon(*corners, orientation="perpendicular")


CAUSE = {
    "area_shape": by_area_shape,
    "crossing": by_crossing,
    "driveway": by_driveway,
    "junction": by_side_street,
    "obstacle": by_obstacle,
    "parking_area": by_parking_area,
    "stop": by_stop,
    "turning": by_turning_circle,
}


def test_every_check_and_reason_has_a_test():
    checks = {path.stem for path in (SQL_DIR / "checks").glob("*.sql")}
    assert checks == BREAK.keys()
    sql = (SQL_DIR / "stages" / "050_cutout.sql").read_text(encoding="utf-8")
    listed = re.search(r"check \(reason in \((.*?)\s*\)\)", sql, re.DOTALL)
    assert listed is not None
    assert set(re.findall(r"'(\w+)'", listed[1])) == CAUSE.keys()


def test_checks_prevent_publishing(conn, osm, run, monkeypatch):
    osm.way((0, 0), (50, 0), (100, 0), parking__both="lane", parking__both__capacity="8")
    query = run()
    execute = pipeline.execute
    before = query("select * from core.segment order by id")
    for name, damage in BREAK.items():

        def execute_after_damage(connection, path, name=name, damage=damage):
            if path.stem == name:
                connection.execute(damage)
            return execute(connection, path)

        monkeypatch.setattr(pipeline, "execute", execute_after_damage)
        result = pipeline.process(conn, load_parameters(), everything=True)
        assert [name in message for message in result.failures.values()] == [True]
        assert query("select * from core.segment order by id") == before


@pytest.mark.parametrize("reason", sorted(CAUSE.keys() - {"area_shape"}))
def test_shown_cutouts_fill_exactly_the_gaps(osm, run, reason):
    """Karte und API zeigen nur, was wirklich vom Parkstreifen abgeht."""
    osm.way((0, 0), (50, 0), (100, 0), parking__both="lane", width="10")
    CAUSE[reason](osm)
    query = run()
    assert query("select distinct reason from core.cutout") == [(reason,)]
    width_m = load_parameters().general[GENERAL_KEYS.index("cutout_width_m")]
    [(shown_m,)] = query("select st_area(st_union(st_transform(geom, 25833))) from api.cutout")
    [(left_m,)] = query("select sum(length_m) from core.segment where area_id is null")
    assert left_m < 199
    assert left_m + shown_m / width_m == pytest.approx(200, abs=0.5)


def test_shape_of_an_area_is_shown_on_its_own_strip(osm, run):
    osm.way((0, 0), (100, 0), parking__left="separate", width="10")
    by_area_shape(osm)
    query = run()
    shown = "select reason, round(st_area(st_transform(geom, 25833))::numeric, 1) from api.cutout"
    assert query(shown) == [("area_shape", 8)]
    assert query("select round(sum(length_m)) from core.segment") == [(36,)]


def test_shown_cutouts_leave_other_streets_alone(osm, run):
    """An der Einmündung wird gegenüber geparkt, dort liegt auch keine Fläche."""
    osm.way((0, 0), (50, 0), (100, 0), parking__both="lane", width="10", name="Hauptstraße")
    osm.way((50, 0), (50, 50), parking__both="lane", width="10", name="Querstraße")
    query = run()
    assert query("""
        select count(*) from api.cutout as c
        inner join api.segment as s on st_length(st_intersection(s.geom, c.geom)::geography) > 0.1
    """) == [(0,)]
    assert query("select streets, count(*) from api.cutout group by 1 order by 1") == [
        ("Hauptstraße", 1),
        ("Querstraße", 2),
    ]
