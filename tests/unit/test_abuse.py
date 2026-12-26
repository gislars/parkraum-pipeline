"""Sperren mit fail2ban: Scanner treffen, echte Anfragen nie (ADR 0030)."""

import configparser
import re
from pathlib import Path

FILTERS = Path(__file__).parents[2] / "proxy" / "fail2ban"
SCANS = [
    "/.env",
    "/.env.production",
    "/api/.env",
    "/.git/config",
    "/.aws/credentials",
    "/wp-login.php",
    "/wp-content/debug.log",
    "/wp-config.php.bak",
    "/info.php?a=1",
    "/actuator/env",
    "/cgi-bin/luci",
]
VISITS = [
    "/",
    "/robots.txt",
    "/favicon.ico",
    "/config.json",
    "/processing.alter_layer/15/17606/10752.pbf",
    "/tiles/api.segment/15/17606/10752.pbf",
    "/export/.tile-version/",
    "/export/berlin/region_berlin.geojson",
    "/api/functions/api.search_street/items.json?query=/.env",
    "/karte.html?strasse=index.php",
]


def matches(name, request, status):
    parser = configparser.ConfigParser()
    parser.read(FILTERS / f"filter-{name}.conf", encoding="utf-8")
    pattern = parser["Definition"]["failregex"].replace("<HOST>", r"(?P<host>\S+)")
    # fail2ban entfernt den Zeitpunkt vor dem Vergleich.
    line = f'192.0.2.1 - - [] "{request}" {status} 153 "-" "Mozilla/5.0"'
    return re.search(pattern, line) is not None


def test_scans_are_recognised():
    found = {path for path in SCANS if matches("parkraum-scan", f"GET {path} HTTP/1.1", 404)}
    assert found == set(SCANS)
    assert not any(matches("parkraum-scan", f"GET {path} HTTP/1.1", 200) for path in SCANS)


def test_visitors_are_not_scanners():
    blocked = [path for path in VISITS if matches("parkraum-scan", f"GET {path} HTTP/1.1", 404)]
    assert blocked == []


def test_only_rejected_requests_count_for_the_limit():
    assert matches("parkraum-limit", "GET /api/ HTTP/1.1", 429)
    assert not matches("parkraum-limit", "GET /api/429 HTTP/1.1", 200)
