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
DASHBOARDS = ROOT / "monitoring/grafana/dashboards"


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
    for path in (*DASHBOARDS.glob("*.json"), ROOT / "monitoring/alerts.yml"):
        used |= set(re.findall(r"parkraum_\w+", path.read_text(encoding="utf-8")))
    assert used
    assert {name for name in used if name not in source} == set()


def test_every_issue_has_its_name_from_the_map():
    """Sonst zeigte das Dashboard für neue Hinweise nur das Kürzel."""
    script = (ROOT / "web/site/app.mjs").read_text(encoding="utf-8")
    block = script.split("const ISSUES = {")[1].split("\n}")[0]
    names = dict(re.findall(r"^  (\w+): \['\w+', '([^']+)'", block, re.MULTILINE))
    assert len(names) > 10
    dashboard = json.loads((DASHBOARDS / "results.json").read_text(encoding="utf-8"))
    for title in ("Offene Hinweise nach Art", "Hinweise nach Art"):
        panel = next(panel for panel in dashboard["panels"] if panel["title"] == title)
        shown = _names(panel)
        # Zwei Arten heißen auf der Karte gleich, dort steht das Kürzel dahinter.
        assert {
            code for code, name in names.items() if not shown.get(code, "").startswith(name)
        } == set()


def _names(panel):
    """Anzeigename je Kürzel, aus Überschreibungen der Kurven oder Zuordnungen der Tabelle."""
    found = {}
    for override in panel["fieldConfig"]["overrides"]:
        for entry in override["properties"]:
            if entry["id"] == "displayName":
                found[override["matcher"]["options"]] = entry["value"]
            if entry["id"] == "mappings":
                found |= {key: value["text"] for key, value in entry["value"][0]["options"].items()}
    return found


def test_blocked_bots_are_counted_by_name():
    """Sonst stünde ein gesperrter Bot im Dashboard nur unter „andere“ oder bei den Programmen."""
    limits = (ROOT / "web/limits.conf").read_text(encoding="utf-8")
    blocked = "|".join(re.findall(r'"~\*\(([\w|-]+)\)"', limits)).split("|")
    script = (ROOT / "web/metrics.js").read_text(encoding="utf-8")
    assert "GPTBot" in blocked
    assert [name for name in blocked if f"'{name}'" not in script] == []
