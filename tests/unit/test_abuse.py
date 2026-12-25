"""Sperren mit fail2ban: Scanner treffen, echte Anfragen nie (ADR 0030)."""

import configparser
import re
from pathlib import Path

import pytest

FILTERS = Path(__file__).parents[2] / "proxy" / "fail2ban"


def matches(name, request, status):
    parser = configparser.ConfigParser()
    parser.read(FILTERS / f"filter-{name}.conf", encoding="utf-8")
    pattern = parser["Definition"]["failregex"].replace("<HOST>", r"(?P<host>\S+)")
    # fail2ban entfernt den Zeitpunkt vor dem Vergleich.
    line = f'192.0.2.1 - - [] "{request}" {status} 153 "-" "Mozilla/5.0"'
    return re.search(pattern, line) is not None


@pytest.mark.parametrize(
    "path",
    [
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
    ],
)
def test_scans_are_recognised(path):
    assert matches("parkraum-scan", f"GET {path} HTTP/1.1", 404)
    assert not matches("parkraum-scan", f"GET {path} HTTP/1.1", 200)


@pytest.mark.parametrize(
    "path",
    [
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
    ],
)
def test_visitors_are_not_scanners(path):
    assert not matches("parkraum-scan", f"GET {path} HTTP/1.1", 404)


def test_only_rejected_requests_count_for_the_limit():
    assert matches("parkraum-limit", "GET /api/ HTTP/1.1", 429)
    assert not matches("parkraum-limit", "GET /api/429 HTTP/1.1", 200)
