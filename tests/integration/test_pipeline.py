"""Ablauf, Veröffentlichung und Kommandozeile."""

import json

import psycopg
import pytest

from parkraum.database import LOCK_RESULT
from tests.integration.osm import OsmFile

LEGACY_SEGMENT_COLUMNS = {
    "id", "osm_type", "osm_id", "side", "highway", "highway_name", "operator_type",
    "highway_width_proc", "surface", "position", "orientation", "capacity_osm",
    "source_capacity_osm", "capacity", "source:capacity", "offset", "length",
    "length_per_capacity", "capacity_status", "geom", "width", "highway_width_proc_effective",
    "parking_access_type",
    "condition_class",
}  # fmt: skip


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
    assert command("export", target)[0] == 0
    assert (target / "space.gpkg").stat().st_size > 0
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


def test_empty_import_keeps_published_result(conn, run, osm, command, tmp_path):
    osm.way((0, 0), (100, 0), parking__both="lane")
    query = run()
    empty = OsmFile()
    empty.node((0, 0), highway="crossing")

    code, output = command("import", empty.write(tmp_path / "leer.osm"))

    assert code == 1
    assert "enthält keine Straßen" in output
    assert query("select count(*) from api.segment") == [(2,)]


def test_failing_stage_is_named(conn, run, osm, command):
    osm.way((0, 0), (100, 0))
    run()
    conn.execute("alter table osm.crossing rename column geom to anders")
    assert "Stufe 050_cutout ist fehlgeschlagen" in command("process", "--all")[1]


def test_import_waits_for_running_calculation(conn, run, osm, command, street):
    run()
    conn.execute("select pg_advisory_lock_shared(%s)", (LOCK_RESULT,))
    assert "Gerade wird gerechnet" in command("import", street)[1]


def test_changed_rules_and_tables_trigger_recalculation(conn, run, osm, command):
    osm.way((0, 0), (100, 0), parking__both="lane")
    query = run()
    assert "Nichts zu tun" in command("process")[1]
    for key in ("rules", "core"):
        conn.execute("update meta.setting set value = 'alt' where key = %s", (key,))
        command("status")
        assert query("select count(*) from api.segment") == [(2,)]
        assert "1 Kacheln" in command("process")[1]
        assert query("select count(*) from api.segment") == [(2,)]


def test_old_views_keep_their_names(run, osm):
    osm.way((0, 0), (100, 0), parking__both="lane")
    query = run()
    columns = query(
        "select column_name from information_schema.columns"
        " where table_schema = 'processing' and table_name = 'parking_segments'"
    )
    assert {row[0] for row in columns} == LEGACY_SEGMENT_COLUMNS
    assert query("select count(*) from processing.parking_spaces") == [(38,)]
    assert query("select count(*) from processing.parking_lanes") == [(2,)]


def test_reader_sees_only_results(conn, run, osm):
    osm.way((0, 0), (100, 0), parking__both="lane")
    run()
    conn.execute("set role parkraum_reader")
    assert conn.execute("select count(*) from api.segment").fetchone() == (2,)
    for statement in ("select 1 from core.segment", "insert into meta.run default values"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(statement)


def test_other_import_rules_need_a_new_import(conn, run, osm, command, street):
    run()
    conn.execute("update meta.setting set value = 'alt' where key = 'style'")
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
    command("import", street)
    assert command("process")[0] == 0
