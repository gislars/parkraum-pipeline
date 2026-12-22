"""Ablauf, Veröffentlichung und Kommandozeile."""

import json

import psycopg
import pytest

from parkraum import cli, pipeline
from parkraum.config import load_parameters
from tests.integration.osm import OsmFile

LEGACY_SEGMENT_COLUMNS = {
    "id", "osm_type", "osm_id", "side", "highway", "highway_name", "operator_type",
    "highway_width_proc", "surface", "position", "orientation", "capacity_osm",
    "source_capacity_osm", "capacity", "source:capacity", "offset", "length",
    "length_per_capacity", "capacity_status", "geom",
}  # fmt: skip


@pytest.fixture
def command(monkeypatch, capsys):
    def call(*arguments):
        monkeypatch.setattr("sys.argv", ["parkraum", *map(str, arguments)])
        with pytest.raises(SystemExit) as result:
            cli.main()
        output = capsys.readouterr()
        return result.value.code, output.out + output.err

    return call


@pytest.fixture
def street(osm, tmp_path):
    osm.way((0, 0), (100, 0), name="Teststraße", parking__both="lane")
    return osm.write(tmp_path / "street.osm")


def test_commands_from_import_to_export(conn, command, street, tmp_path):
    assert "Noch kein Lauf" in command("status")[1]
    assert command("process")[0] == 1
    assert command("export")[0] == 1
    assert command("import", street)[0] == 0
    code, output = command("process")
    assert code == 0
    assert "050_segment" in output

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


def test_failed_check_keeps_published_result(conn, run, osm, command, tmp_path):
    osm.way((0, 0), (100, 0), parking__both="lane")
    query = run()
    empty = OsmFile()
    empty.node((0, 0), highway="crossing")
    command("import", empty.write(tmp_path / "leer.osm"))

    code, output = command("process")

    assert code == 1
    assert "roads_present" in output
    assert query("select count(*) from api.segment") == [(2,)]
    assert query("select status from meta.run order by id") == [("published",), ("failed",)]


def test_failing_stage_is_named(conn, run, osm, command):
    osm.way((0, 0), (100, 0))
    run()
    conn.execute("alter table osm.crossing rename column geom to anders")
    assert "Stufe 040_cutout ist fehlgeschlagen" in command("process")[1]


def test_only_one_run_at_a_time(conn, run, osm, command):
    osm.way((0, 0), (100, 0))
    run()
    conn.execute("select pg_advisory_lock(%s)", (pipeline.LOCK_ID,))
    assert "bereits eine Verarbeitung" in command("process")[1]


def test_result_is_reproducible(conn, run, osm):
    osm.way((0, 0), (50, 0), (100, 0), parking__both="lane")
    osm.way((50, 0), (50, 50), parking__both="lane")
    query = run()
    snapshot = "select id, way_id, capacity, st_asewkt(geom) from api.segment order by id"
    before = query(snapshot)
    pipeline.process(conn, load_parameters(), lambda stage, seconds: None)
    assert query(snapshot) == before


def test_legacy_views_keep_their_names(run, osm):
    osm.way((0, 0), (100, 0), parking__both="lane")
    query = run()
    columns = query(
        "select column_name from information_schema.columns"
        " where table_schema = 'legacy' and table_name = 'parking_segments'"
    )
    assert {row[0] for row in columns} == LEGACY_SEGMENT_COLUMNS
    assert query("select count(*) from legacy.parking_spaces") == [(38,)]
    assert query("select count(*) from legacy.parking_lanes") == [(2,)]


def test_reader_sees_only_results(conn, run, osm):
    osm.way((0, 0), (100, 0), parking__both="lane")
    run()
    conn.execute("set role parkraum_reader")
    assert conn.execute("select count(*) from api.segment").fetchone() == (2,)
    for statement in ("select 1 from core.segment", "insert into meta.run default values"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(statement)
