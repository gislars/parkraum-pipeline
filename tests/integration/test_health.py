"""Zustandsprüfung mit Datenbank und das Protokoll der Durchgänge von follow."""

import re

import psycopg
import pytest

from parkraum import cli, health, metrics, pipeline
from parkraum.config import load_parameters
from parkraum.database import connect, setup
from parkraum.health import Level, Settings
from tests.integration.conftest import build_street
from tests.integration.osm import OsmFile


@pytest.fixture
def follow(command, monkeypatch):
    """Führt so viele Durchgänge aus und liefert Ausgabe und Pausen."""

    def call(server, *arguments, rounds=1):
        pauses = []

        def pause(seconds):
            pauses.append(seconds)
            if len(pauses) == rounds:
                raise SystemExit(0)

        monkeypatch.setattr(cli.time, "sleep", pause)
        return command("follow", "--server", server, *arguments)[1], pauses

    return call


def fill_metrics(conn):
    """Was ein kleines Netz nicht hergibt: einen Hinweis, aufgeräumte Tabellen und Kennzahlen."""
    conn.execute(
        "insert into meta.issue_change values (now(), 'Alle', 'side_and_both', 'new', 'osm', 1)"
    )
    conn.execute("vacuum")
    pipeline.refresh_statistics(conn, load_parameters())


def levels(conn):
    return {finding.name: finding.level for finding in health.check_database(conn, Settings())}


def test_failed_rounds_are_recorded_and_repeated(one_street, follow, diff_server):
    broken = f"{diff_server.url}/fehlt"
    output, pauses = follow(broken, "--interval", "60", rounds=2)
    assert output.count("nächster Versuch folgt") == 2
    assert all(0 <= seconds <= 60 for seconds in pauses)
    _, pauses = follow(broken, rounds=2)  # bei täglichem Takt schon nach einer Stunde
    assert all(3000 < seconds <= 3600 for seconds in pauses)

    output, pauses = follow(diff_server.url)
    assert "Fehler" not in output
    assert pauses[0] > 80_000
    rows = one_street.execute(
        "select error is null, finished_at >= started_at from meta.follow order by id"
    ).fetchall()
    assert rows == [(False, True)] * 4 + [(True, True)]


def test_follow_survives_a_missing_database(follow, monkeypatch):
    monkeypatch.setenv("PGPORT", "1")
    output, pauses = follow("http://127.0.0.1:1", rounds=2)
    assert output.count("nächster Versuch folgt") == 2
    assert len(pauses) == 2


def test_old_data_and_waiting_cells_are_problems(one_street, follow, diff_server):
    assert levels(one_street)["Aktualisierung"] is Level.PROBLEM  # noch kein Durchgang
    follow(diff_server.url)
    one_street.execute(
        "update osm.osm2pgsql_properties set value = to_char(now() at time zone 'utc',"
        """ 'YYYY-MM-DD"T"HH24:MI:SS"Z"') where property = 'replication_timestamp'"""
    )
    healthy = levels(one_street)
    assert set(healthy.values()) == {Level.OK}

    follow(f"{diff_server.url}/fehlt")
    assert levels(one_street)["Aktualisierung"] is Level.HINT

    one_street.execute("update meta.follow set finished_at = now() - interval '31 hours'")
    one_street.execute("update meta.cell set queued_at = now() - interval '31 hours', priority = 0")
    one_street.execute(
        "update osm.osm2pgsql_properties set value = '2026-01-01T00:00:00Z'"
        " where property = 'replication_timestamp'"
    )
    assert levels(one_street) == {
        "Aktualisierung": Level.PROBLEM,
        "OSM-Daten": Level.PROBLEM,
        "Warteschlange": Level.PROBLEM,
        "Kacheln": Level.OK,
    }


def test_new_regions_may_wait_and_broken_cells_are_a_hint(one_street):
    one_street.execute(
        "update meta.cell set queued_at = now() - interval '9 days', priority = 1, error = 'x'"
    )
    found = levels(one_street)
    assert (found["Warteschlange"], found["Kacheln"]) == (Level.OK, Level.HINT)


def test_health_command_reports_problems(conn, command, monkeypatch):
    monkeypatch.setenv("WEB_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("TILES_URL", "http://127.0.0.1:1")
    code, output = command("health")
    assert (code, "Noch kein Import" in output) == (1, True)
    setup(conn)
    assert "Noch kein Import" in command("health")[1]

    monkeypatch.setenv("PGPORT", "1")
    code, output = command("health")
    assert (code, "Datenbank: antwortet nicht" in output) == (1, True)
    assert "Startseite: antwortet nicht" in output


def test_metrics_need_no_import_but_a_database(conn, monkeypatch):
    text = metrics.collect()
    assert "parkraum_database_up{} 1.0" in text
    assert "parkraum_cells{" not in text
    monkeypatch.setenv("PGPORT", "1")
    assert "parkraum_database_up{} 0.0" in metrics.collect()


def test_metrics_show_data_and_rounds(one_street, follow, diff_server):
    follow(diff_server.url)
    fill_metrics(one_street)
    one_street.execute("update meta.cell set error = 'x', queued_at = null")
    text = metrics.collect()
    names = set(re.findall(r"^(parkraum_\w+)\{", text, re.MULTILINE))
    assert names >= {name for name, _, _ in metrics.QUERIES} | {"parkraum_database_up"}
    assert 'parkraum_run_stage_seconds{stage="publish"}' in text
    assert 'parkraum_cells{state="waiting"} 0.0' in text
    assert 'parkraum_follow_step_seconds{step="update"}' in text
    assert 'parkraum_follow_step_seconds{step="process"}' in text
    assert "parkraum_follow_succeeded{} 1.0" in text
    assert 'parkraum_cells{state="failed"} 0.0' not in text
    assert "/tiles/api.segment/15/" in health.targets(Settings())


def test_monitor_reads_with_its_own_role(one_street, tmp_path, command, monkeypatch):
    monkeypatch.setenv("MONITOR_PASSWORD", "test")
    # Ein weiterer Import legt die Tabellen in osm neu an, die Rechte müssen bleiben.
    osm = OsmFile()
    build_street(osm)
    assert command("import", osm.write(tmp_path / "again.osm"))[0] == 0
    one_street.execute(
        "insert into meta.follow (started_at, steps, cells) values (now(), '{\"a\": 1}', 1)"
    )
    fill_metrics(one_street)
    everything = levels(one_street)

    monkeypatch.setenv("PGUSER", "parkraum_monitor")
    names = set(re.findall(r"^(parkraum_\w+)\{", metrics.collect(), re.MULTILINE))
    assert names >= {name for name, _, _ in metrics.QUERIES}
    assert "/tiles/api.segment/15/" in health.targets(Settings())
    with connect() as conn:
        assert levels(conn) == everything
        # Auch Verbindungen anderer Nutzer zählen.
        others = (
            "select count(*) from pg_stat_activity where usename != current_user and state != ''"
        )
        assert conn.execute(others).fetchone() > (0,)
        for statement in (
            "select 1 from core.segment",
            "select 1 from meta.setting",
            "insert into meta.follow (started_at) values (now())",
            "update meta.cell set error = null",
            "create table meta.other (id integer)",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(statement)
