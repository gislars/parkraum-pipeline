"""Jede Prüfabfrage und jeder Ausstanzgrund muss nachweislich wirken.

Die Python-Abdeckung sieht SQL nicht. Kommt dort eine Prüfung oder ein Grund ohne
Eintrag in diesen Listen hinzu, schlagen die Tests fehl.
"""

import re

import pytest

from parkraum import pipeline
from parkraum.config import load_parameters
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


CAUSE = {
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


@pytest.mark.parametrize("reason", CAUSE)
def test_reason_cuts_out(osm, run, reason):
    osm.way((0, 0), (50, 0), (100, 0), parking__both="lane", width="10")
    CAUSE[reason](osm)
    query = run()
    assert query("select distinct reason from core.cutout") == [(reason,)]
    assert query("select sum(length_m) < 199 from core.segment where area_id is null") == [(True,)]


def test_cutouts_are_listed_once(osm, run):
    """Eine Kreuzung sperrt beide Straßenseiten mit derselben Fläche."""
    osm.way((0, 0), (50, 0), (100, 0), parking__both="lane", name="Hauptstraße")
    osm.way((50, -50), (50, 0), (50, 50), name="Querstraße")
    query = run()
    [(stored, different)] = query("select count(*), count(distinct geom) from core.cutout")
    assert stored > different > 0
    assert query("select count(*), min(reason), max(reason) from api.cutout") == [
        (different, "junction", "junction")
    ]
    assert query("select distinct streets from api.cutout") == [("Hauptstraße",)]
