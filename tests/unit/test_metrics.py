"""Messwerte für Prometheus und Alarme von dort (ADR 0029)."""

import json
import re
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from parkraum import health, metrics
from parkraum.health import Finding, Level, Settings

ROOT = Path(__file__).parents[2]


@pytest.fixture
def serve():
    servers = []

    def start(pages):
        server = metrics.serve(pages, port=0)
        servers.append(server)
        return f"http://127.0.0.1:{server.server_port}"

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_values_use_the_prometheus_format():
    text = metrics.render("name", "Erklärung", [({"a": 'x"y'}, 1), ({}, 2.5)])
    assert text == '# HELP name Erklärung\n# TYPE name gauge\nname{a="x\\"y"} 1.0\nname{} 2.5\n'


def test_only_known_pages_are_served(serve):
    url = serve({"/metrics": lambda: "wert 1\n"})
    with urlopen(f"{url}/metrics") as response:  # noqa: S310
        assert response.read() == b"wert 1\n"
    with pytest.raises(HTTPError, match="404"):
        urlopen(f"{url}/anderes")  # noqa: S310


def test_findings_become_values():
    text = health._render([Finding("Festplatte", Level.HINT, "90 % belegt")])
    assert 'parkraum_check{name="Festplatte"} 1.0' in text


@pytest.mark.parametrize(
    ("alerts", "level", "text"),
    [
        ([], Level.OK, "kein Alarm"),
        ([("pending", "Bald")], Level.OK, "kein Alarm"),
        ([("firing", "B"), ("firing", "A"), ("firing", "A")], Level.PROBLEM, "A; B"),
    ],
)
def test_alerts_become_findings(serve, alerts, level, text):
    data = [{"state": state, "annotations": {"summary": summary}} for state, summary in alerts]
    url = serve({"/api/v1/alerts": lambda: json.dumps({"data": {"alerts": data}})})
    assert health.check_alerts(Settings(prometheus_url=url)) == [Finding("Prometheus", level, text)]


def test_missing_prometheus_is_a_problem_only_if_expected(serve):
    assert health.check_alerts(Settings()) == []
    for url in ("http://127.0.0.1:1", serve({"/api/v1/alerts": lambda: "kaputt"})):
        assert health.check_alerts(Settings(prometheus_url=url))[0].level is Level.PROBLEM


def test_public_address_is_measured_only_with_a_certificate(monkeypatch):
    monkeypatch.setenv("PGPORT", "1")  # auch ohne Datenbank
    monkeypatch.setenv("PGHOST", "127.0.0.1")

    def names(url):
        found = json.loads(health.targets(Settings(public_url=url)))
        return [entry["labels"]["page"] for entry in found]

    assert names("http://localhost:8080") == ["Startseite", "API"]
    assert names("https://example.org") == ["Startseite", "API", "Öffentliche Adresse"]


def test_dashboard_and_alerts_use_existing_metrics():
    """Sonst bliebe eine Kurve leer oder ein Alarm stumm, ohne dass es auffällt."""
    source = "".join(
        (ROOT / name).read_text(encoding="utf-8")
        for name in ("src/parkraum/metrics.py", "src/parkraum/health.py", "web/metrics.js")
    )
    used = set()
    for name in (
        "grafana/dashboards/parkraum.json",
        "grafana/dashboards/server.json",
        "alerts.yml",
    ):
        used |= set(
            re.findall(r"parkraum_\w+", (ROOT / "monitoring" / name).read_text(encoding="utf-8"))
        )
    assert used
    assert {name for name in used if name not in source} == set()
