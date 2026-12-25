"""Zustandsprüfung mit Datenbank und das Protokoll der Durchgänge von follow."""

import re

import pytest

from parkraum import cli, health, metrics
from parkraum.database import setup
from parkraum.health import Level, Settings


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


def levels(conn):
    return {finding.name: finding.level for finding in health.check_database(conn, Settings())}


def test_every_round_is_recorded(run, osm, follow, diff_server):
    osm.way((0, 0), (100, 0), parking__both="lane")
    query = run()
    follow(f"{diff_server.url}/fehlt")
    follow(diff_server.url)
    rows = query("select error, finished_at >= started_at from meta.follow order by id")
    assert [(error is None, is_later) for error, is_later in rows] == [(False, True), (True, True)]


def test_failed_round_is_repeated_after_an_hour(run, osm, follow, diff_server):
    osm.way((0, 0), (100, 0), parking__both="lane")
    run()
    _, pauses = follow(f"{diff_server.url}/fehlt", rounds=2)
    assert all(3000 < seconds <= 3600 for seconds in pauses)
    _, pauses = follow(diff_server.url)
    assert pauses[0] > 80_000


def test_follow_survives_a_missing_database(follow, monkeypatch):
    monkeypatch.setenv("PGPORT", "1")
    output, pauses = follow("http://127.0.0.1:1", rounds=2)
    assert output.count("nächster Versuch folgt") == 2
    assert len(pauses) == 2


def test_old_data_and_waiting_cells_are_problems(conn, run, osm, follow, diff_server):
    osm.way((0, 0), (100, 0), parking__both="lane")
    run()
    assert levels(conn)["Aktualisierung"] is Level.PROBLEM  # noch kein Durchgang
    follow(diff_server.url)
    conn.execute(
        "update osm.osm2pgsql_properties set value = to_char(now() at time zone 'utc',"
        """ 'YYYY-MM-DD"T"HH24:MI:SS"Z"') where property = 'replication_timestamp'"""
    )
    healthy = levels(conn)
    assert set(healthy.values()) == {Level.OK}

    follow(f"{diff_server.url}/fehlt")
    assert levels(conn)["Aktualisierung"] is Level.HINT

    conn.execute("update meta.follow set finished_at = now() - interval '31 hours'")
    conn.execute("update meta.cell set queued_at = now() - interval '31 hours', priority = 0")
    conn.execute(
        "update osm.osm2pgsql_properties set value = '2026-01-01T00:00:00Z'"
        " where property = 'replication_timestamp'"
    )
    assert levels(conn) == {
        "Aktualisierung": Level.PROBLEM,
        "OSM-Daten": Level.PROBLEM,
        "Warteschlange": Level.PROBLEM,
        "Kacheln": Level.OK,
    }


def test_new_regions_may_wait_and_broken_cells_are_a_hint(conn, run, osm):
    osm.way((0, 0), (100, 0), parking__both="lane")
    run()
    conn.execute(
        "update meta.cell set queued_at = now() - interval '9 days', priority = 1, error = 'x'"
    )
    found = levels(conn)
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


def test_monitor_command_starts_watching(command, monkeypatch):
    seen = []
    monkeypatch.setattr(health, "watch", seen.append)
    assert command("monitor")[0] == 0
    assert isinstance(seen[0], Settings)


def test_metrics_need_no_import_but_a_database(conn, monkeypatch):
    text = metrics.collect()
    assert "parkraum_database_up{} 1.0" in text
    assert "parkraum_cells{" not in text
    monkeypatch.setenv("PGPORT", "1")
    assert "parkraum_database_up{} 0.0" in metrics.collect()


def test_metrics_show_data_and_rounds(conn, run, osm, follow, diff_server):
    osm.way((0, 0), (100, 0), parking__both="lane")
    run()
    follow(diff_server.url)
    conn.execute("update meta.cell set error = 'x', queued_at = null")
    text = metrics.collect()
    names = set(re.findall(r"^(parkraum_\w+)\{", text, re.MULTILINE))
    assert names >= {name for name, _, _ in metrics.QUERIES} | {"parkraum_database_up"}
    assert 'parkraum_run_stage_seconds{stage="publish"}' in text
    assert 'parkraum_cells{state="waiting"} 0.0' in text
    assert 'parkraum_cells{state="failed"} 0.0' not in text
    assert "/tiles/api.segment/15/" in health.targets(Settings())
