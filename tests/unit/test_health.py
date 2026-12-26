"""Zustandsprüfung ohne Datenbank: Webserver, Dateien, Festplatte und Meldung nach außen."""

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace

import pytest

from parkraum import health
from parkraum.errors import ParkraumError
from parkraum.health import Finding, Level, Settings

OK = [Finding("Startseite", Level.OK, "antwortet")]
BROKEN = [Finding("Startseite", Level.PROBLEM, "antwortet nicht")]


@pytest.fixture
def server():
    """Nimmt alles an, Adressen mit `kaputt` scheitern."""
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            self.send_response(500 if "kaputt" in self.path else 200)
            self.end_headers()

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            requests.append((self.path, body))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=httpd.serve_forever, args=(0.01,), daemon=True).start()
    yield SimpleNamespace(url=f"http://127.0.0.1:{httpd.server_port}", requests=requests)
    httpd.shutdown()
    httpd.server_close()


def watch(monkeypatch, settings, results):
    """Lässt die Überwachung einmal je Ergebnis laufen."""
    remaining = list(results)

    def pause(_):
        if not remaining:
            raise SystemExit(0)

    monkeypatch.setattr(health, "check", lambda _: remaining.pop(0))
    monkeypatch.setattr(health.metrics, "serve", lambda _: None)
    monkeypatch.setattr(health, "time", SimpleNamespace(sleep=pause))
    with pytest.raises(SystemExit):
        health.watch(settings)


def test_settings_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("FOLLOW_INTERVAL", "3600")
    monkeypatch.setenv("DOWNLOADS_EVERY", "")
    monkeypatch.setenv("HEALTHCHECK_URL", "https://example.org/abc/")
    settings = Settings.from_environment()
    assert settings.follow_hours == 1
    assert settings.downloads_hours == 24
    assert settings.ping_url == "https://example.org/abc"


@pytest.mark.parametrize(
    ("name", "value"), [("HEALTHCHECK_URL", "file:///etc/passwd"), ("FOLLOW_INTERVAL", "täglich")]
)
def test_wrong_settings_are_named(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ParkraumError, match=name):
        Settings.from_environment()


def test_web_services_are_checked(server):
    settings = Settings(web_url=server.url, tiles_url=f"{server.url}/kaputt")
    found = {finding.name: finding.level for finding in health.check_web(settings, (15, 1, 2))}
    assert found == {"Startseite": Level.OK, "API": Level.OK, "Kachel": Level.PROBLEM}
    assert "/kaputt/tiles/api.segment/15/1/2.pbf" in server.requests


def test_downloads_must_be_recent(tmp_path):
    settings = Settings(downloads=tmp_path)
    assert health.check_downloads(settings)[0].level is Level.PROBLEM
    path = tmp_path / "exports.json"
    path.touch()
    assert health.check_downloads(settings)[0].level is Level.OK
    old = path.stat().st_mtime - 31 * 3600
    os.utime(path, (old, old))
    assert health.check_downloads(settings)[0].level is Level.PROBLEM
    assert health.check_downloads(Settings(downloads=tmp_path, downloads_hours=0)) == []


@pytest.mark.parametrize(("used", "level"), [(80, Level.OK), (90, Level.HINT), (96, Level.PROBLEM)])
def test_disk_warns_before_it_is_full(monkeypatch, tmp_path, used, level):
    # Wie bei `df`: Für root reservierter Platz zählt nicht als frei.
    usage = SimpleNamespace(total=110, used=used, free=100 - used)
    monkeypatch.setattr(health.shutil, "disk_usage", lambda _: usage)
    found = health.check_disk(Settings(downloads=tmp_path / "fehlt"))
    assert [finding.level for finding in found] == [level]
    assert f"{used} %" in found[0].text


def test_ping_tells_success_and_lasting_problems(monkeypatch, server, capsys):
    settings = Settings(ping_url=f"{server.url}/abc")
    watch(monkeypatch, settings, [OK, BROKEN, BROKEN, OK, BROKEN, BROKEN, BROKEN])
    # Kurze Störungen melden nichts, erst die dritte in Folge.
    assert [path for path, _ in server.requests] == ["/abc", "/abc", "/abc/fail"]
    assert "Startseite: antwortet nicht" in server.requests[-1][1]
    # Ins Protokoll kommt nur, was sich ändert.
    assert capsys.readouterr().out.count("antwortet nicht") == 2


def test_unreachable_ping_service_does_not_stop_monitoring(monkeypatch, capsys):
    settings = Settings(ping_url="http://127.0.0.1:1/geheim")
    watch(monkeypatch, settings, [OK, OK])
    output = capsys.readouterr()
    assert output.err.count("Meldung nach außen gescheitert") == 2
    assert "geheim" not in output.out + output.err


def test_monitoring_without_ping_says_so(monkeypatch, capsys):
    watch(monkeypatch, Settings(), [OK])
    assert "HEALTHCHECK_URL" in capsys.readouterr().out
