"""Ablauf, Veröffentlichung und Kommandozeile."""

import json

import psycopg
import pytest

from parkraum import database
from parkraum.database import LOCK_RESULT
from tests.integration.osm import OsmFile


@pytest.fixture
def street(osm, tmp_path):
    osm.way((0, 0), (100, 0), name="Teststraße", parking__both="lane")
    return osm.write(tmp_path / "street.osm")


def test_commands_from_import_to_export(conn, command, street, tmp_path):
    assert "Noch kein Lauf" in command("status")[1]
    assert command("process")[0] == 1
    assert "Noch keine Region" in command("region", "list")[1]
    assert command("import", street)[0] == 0
    assert "Noch keine Region" in command("process", "--all")[1]
    assert command("region", "add", "test", "--bbox", "14,52,16,53")[0] == 0
    code, output = command("process")
    assert code == 0
    assert "060_segment" in output

    assert "38 Stellplätze · 100.0 % der Straßenseiten" in command("status")[1]

    target = tmp_path / "ausgabe"
    assert command("export", target, "--format", "geojson")[0] == 0
    collection = json.loads((target / "segment.geojson").read_text())
    assert len(collection["features"]) == 2
    assert collection["features"][0]["properties"]["name"] == "Teststraße"
    assert "Unbekanntes Format" in command("export", target, "--format", "shp")[1]

    # Ein erneuter Import lässt das veröffentlichte Ergebnis stehen.
    assert command("import", street)[0] == 0
    assert "38 Stellplätze" in command("status")[1]


def test_expected_errors_have_no_stacktrace(conn, command, tmp_path, monkeypatch):
    code, output = command("import", tmp_path / "fehlt.pbf")
    assert (code, "OSM-Datei nicht gefunden" in output) == (1, True)

    broken = tmp_path / "kaputt.osm"
    broken.write_text("kein XML")
    assert "osm2pgsql ist fehlgeschlagen" in command("import", broken)[1]

    monkeypatch.setenv("PATH", "")
    assert "nicht installiert" in command("import", broken)[1]

    monkeypatch.setenv("PGHOST", "127.0.0.1")
    assert "Keine Verbindung" in command("status")[1]


def test_empty_import_keeps_published_result(one_street, command, tmp_path):
    empty = OsmFile()
    empty.node((0, 0), highway="crossing")

    code, output = command("import", empty.write(tmp_path / "leer.osm"))

    assert code == 1
    assert "enthält keine Straßen" in output
    assert one_street.execute("select count(*) from api.segment").fetchall() == [(2,)]


def test_failing_stage_is_named(conn, run, osm, command):
    osm.way((0, 0), (100, 0))
    run()
    conn.execute("alter table osm.crossing rename column geom to anders")
    assert "Stufe 050_cutout ist fehlgeschlagen" in command("process", "--all")[1]


def test_import_waits_for_running_calculation(conn, run, osm, command, street):
    run()
    conn.execute("select pg_advisory_lock_shared(%s)", (LOCK_RESULT,))
    assert "Gerade wird gerechnet" in command("import", street)[1]


def test_queries_do_not_wait_for_a_running_calculation(one_street, command, monkeypatch):
    monkeypatch.setenv("PGOPTIONS", "-c statement_timeout=2s")
    with one_street.transaction():
        # Diese Sperren hält ein Stapel, während er rechnet und veröffentlicht.
        one_street.execute("lock table meta.cell, meta.run in row exclusive mode")
        assert "38 Stellplätze" in command("status")[1]
        assert "Region test" in command("region", "list")[1]


def test_queries_leave_an_empty_database_untouched(conn, command):
    assert "Noch kein Lauf" in command("status")[1]
    assert "Noch keine Region" in command("region", "list")[1]
    assert conn.execute("select to_regnamespace('meta')").fetchone() == (None,)

    assert command("prepare")[0] == 0
    assert conn.execute("select count(*) from api.segment").fetchone() == (0,)
    assert "Noch kein Lauf" in command("status")[1]


def test_changed_rules_and_tables_trigger_recalculation(one_street, command):
    count = "select count(*) from api.segment"
    assert "Nichts zu tun" in command("process")[1]
    for key in ("rules", "core"):
        one_street.execute("update meta.setting set value = 'alt' where key = %s", (key,))
        command("status")
        assert one_street.execute(count).fetchall() == [(2,)]
        assert "1 Kacheln" in command("process")[1]
        assert one_street.execute(count).fetchall() == [(2,)]


def test_changed_tables_wait_for_running_calculation(one_street, command):
    one_street.execute("update meta.setting set value = 'alt' where key = 'core'")
    one_street.execute("select pg_advisory_lock_shared(%s)", (LOCK_RESULT,))
    code, output = command("process")
    assert (code, "Gerade läuft ein Import oder eine Berechnung" in output) == (1, True)
    assert one_street.execute("select count(*) from api.segment").fetchone() == (2,)


def test_changed_tables_do_not_block_readers(one_street, command, monkeypatch):
    """Wer lange liest, hielte sonst beim Erneuern auch alle neuen Anfragen der Karte auf."""
    monkeypatch.setenv("PGOPTIONS", "-c statement_timeout=5s")  # statt ewig zu warten
    monkeypatch.setattr(database, "RENEW_LOCK_TIMEOUT", "100ms")
    monkeypatch.setattr(database, "RENEW_ATTEMPTS", 3)
    pauses = []
    monkeypatch.setattr(database, "sleep", pauses.append)
    count = "select count(*) from api.segment"
    one_street.execute("update meta.setting set value = 'alt' where key = 'core'")

    with database.connect() as reader:
        reader.execute("begin")
        reader.execute(count)
        code, output = command("process")
        assert (code, "lesen gerade" in output, len(pauses)) == (1, True, 2)
        assert one_street.execute(count).fetchone() == (2,)

        # Wird der Leser zwischendurch fertig, gelingt es beim nächsten Versuch.
        monkeypatch.setattr(database, "sleep", lambda _: reader.execute("rollback"))
        assert "1 Kacheln" in command("process")[1]
    assert one_street.execute(count).fetchone() == (2,)


def test_reader_sees_only_results(one_street):
    one_street.execute("set role parkraum_reader")
    assert one_street.execute("select count(*) from api.segment").fetchone() == (2,)
    for statement in ("select 1 from core.segment", "insert into meta.run default values"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            one_street.execute(statement)


def test_other_import_rules_need_a_new_import(conn, run, osm, command, street):
    run()
    # Auch wenn sich zugleich die Ergebnistabellen geändert haben, bleibt das alte Ergebnis stehen.
    conn.execute("update meta.setting set value = 'alt' where key in ('style', 'core')")
    # Tabellen neuer Regeln fehlen in einem alten Bestand.
    conn.execute("drop table osm.parking_lot")
    for arguments in (
        ["process"],
        ["update"],
        ["region", "add", "neu", "--bbox", "14,52,16,53"],
        ["region", "remove", "test"],
    ):
        code, output = command(*arguments)
        assert (code, "passt nicht mehr zu dieser Version" in output) == (1, True)
        assert conn.execute("select count(*) from api.segment").fetchone() == (2,)
    command("import", street)
    assert command("process")[0] == 0
