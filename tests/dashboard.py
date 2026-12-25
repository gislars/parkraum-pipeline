"""Fragt über Grafana jede Kurve des Dashboards ab. Nur für tests/readme.sh, nach `make metrics`."""

import json
import sys
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

GRAFANA = sys.argv[1]
WAIT_SECONDS = 90
DASHBOARD = Path(__file__).parents[1] / "monitoring/grafana/dashboards/parkraum.json"
# Fehlen ohne Zertifikat, ohne gescheiterte Anfragen und ohne `make follow` zu Recht.
MAY_BE_EMPTY = ("probe_ssl_earliest_cert_expiry", "4xx|5xx", "parkraum_follow")


def query(expression):
    path = "/api/datasources/proxy/uid/prometheus/api/v1/query?query="
    with urlopen(GRAFANA + path + quote(expression), timeout=10) as response:  # noqa: S310
        return json.load(response)["data"]["result"]


def problems(expressions):
    try:
        down = [row["metric"]["job"] for row in query("up == 0")]
        failed = [row["metric"]["instance"] for row in query("probe_success == 0")]
        empty = [text for text in expressions if not query(text)]
    except OSError as error:
        return [str(error)]
    return [*down, *failed, *empty]


panels = json.loads(DASHBOARD.read_text(encoding="utf-8"))["panels"]
expressions = [target["expr"] for panel in panels for target in panel.get("targets", [])]
expressions = [text for text in expressions if not any(name in text for name in MAY_BE_EMPTY)]
end = time.monotonic() + WAIT_SECONDS
while found := problems(expressions):
    if time.monotonic() > end:
        sys.exit("Im Dashboard fehlt: " + "; ".join(found))
    time.sleep(3)
