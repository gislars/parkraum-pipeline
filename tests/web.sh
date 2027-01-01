#!/usr/bin/env bash
# Prüft Webserver, Kacheldienst und API mit einem kleinen künstlichen Netz: Adressen, CORS, Zwischenspeicher,
# gesperrte Tabellen, Limits und Bots. Die Ports vergibt Docker, vorhandene Daten bleiben unberührt.
set -euo pipefail
cd "$(dirname "$0")/.."

fail() { echo "$1"; exit 1; }

if test "${1:-}" != run; then
    export COMPOSE_PROJECT_NAME=parkraum-webtest COMPOSE_FILE=compose.yaml:tests/compose.web.yaml
    export DB_PORT=0 WEB_PORT=0 DB_PASSWORD=test READER_PASSWORD=test
    WORK=$(mktemp -d -t parkraum-web.XXXXXX) GID=$(id -g)
    export WORK UID GID
    test -z "$(docker compose ps -q)" || fail "Der Webtest läuft schon"
    trap 'docker compose --profile web down --volumes --timeout 1 > /dev/null 2>&1; rm -rf "$WORK"' EXIT
    docker compose pull --quiet db
    docker compose --profile web build --quiet pipeline tiles features web
    docker compose up -d --wait db > /dev/null 2>&1
    # Harte Grenze für die Prüfung selbst, nur lokal, siehe AGENTS.md. 0 heißt ohne Grenze.
    timeout "$(test -n "${CI:-}" && echo 0 || echo 20)" "$0" run ||
        fail "Webtest gescheitert (lokal bricht er nach 20 Sekunden ab)"
    exit
fi

mkdir -p "$WORK/data" "$WORK/output/downloads"
tile=$(python3 - "$WORK/data/web.osm" << 'PYTHON'
import sys
from math import asinh, pi, radians, tan
from pathlib import Path

from tests.integration.osm import LAT, LON, OsmFile

osm = OsmFile()
for y in range(0, 500, 100):
    osm.way((0, y), (200, y), name=f"Allee {y}", parking__both="lane")
osm.write(Path(sys.argv[1]))
print(f"15/{int((LON + 180) / 360 * 2**15)}/{int((1 - asinh(tan(radians(LAT))) / pi) * 2**14)}.pbf")
PYTHON
)
docker compose run --rm -T --entrypoint sh pipeline -ec '
    parkraum import data/web.osm
    parkraum region add test --bbox 14.9,52.4,15.1,52.6
    parkraum process
    parkraum downloads
' > "$WORK/step.log" 2>&1 < /dev/null || { tail -n 20 "$WORK/step.log"; exit 1; }
docker compose --profile web up -d --wait web tiles features > "$WORK/step.log" 2>&1 || { cat "$WORK/step.log"; exit 1; }
web="http://$(docker compose port web 8080)"
answer() { curl -sS -m 10 -o /dev/null -w '%{http_code}' "$@"; }

# Alle Adressen, die der Webserver verspricht: die neuen und die der alten Anwendungen
buffers=$(for name in amenity_parking_points amenity_parking_poly driveways highways kerb_intersections \
    obstacle pedestrian_crossings pt_bus pt_tram ramps; do printf ',processing.buffer_%s' "$name"; done)
pages=$(cd web/site && printf '/%s ' *)
for path in / $pages /maplibre/maplibre-gl.mjs /index.json /processing.parking_segments.json \
    "/processing.parking_segments,processing.parking_segments_label/$tile" "/processing.parking_poly/$tile" \
    "/processing.boundaries_stats/$tile" "/${buffers#,}/$tile" "/tiles/api.segment/$tile" \
    "/tiles/api.street_section/$tile" /tiles/ \
    /api/api.html "/api/functions/api.search_street/items.json?query=a" \
    "/api/functions/api.street_section_details/items.json?section_id=a" \
    "/api/functions/api.segment_side/items.json?segment=1" \
    "/api/collections/api.statistics/items.json?limit=1&transform=ST_PointOnSurface" /export/exports.json \
    /export/test/parking_segments_test.gpkg /export/test/region_test.geojson /export/test/history.json \
    /export/test/files.json; do
    head=$(curl -fsS -m 10 -D - -o /dev/null "$web$path") || fail "Scheitert: $path"
    test "$(grep -ci '^access-control-allow-origin: \*' <<< "$head")" = 1 || fail "CORS falsch: $path"
done
curl -fsS -D - -o /dev/null "$web/export/test/QUELLE.txt" | grep -qi '^content-type: text/plain; charset=utf-8' \
    || fail "Kodierung der Quellenangabe fehlt"
# Listen und Filter hängen an den Bibliotheken der selbst gebauten API (ADR 0031).
features="$web/api/collections/api.segment/items.json"
curl -fsS "$features?limit=1" | grep -q '"restrictions":\[' || fail "Die API liefert Listen in falscher Form"
curl -fsS "$features?limit=1&filter=length_m%20%3E%2010" | grep -q '"type":"Feature"' || fail "CQL-Filter scheitert"
curl -fsS "$web/api/api.json" | grep -q '"openapi":"3' || fail "Beschreibung der API fehlt"

# Gespeicherte Kacheln gelten, bis sich ihre Daten ändern (ADR 0023).
tag=$(curl -fsS -D - -o "$WORK/tile" "$web/tiles/api.segment/$tile" | tr -d '\r' | sed -n 's/^etag: //Ip')
test -s "$WORK/tile" || fail "Die Kachel ist leer"
test -n "$tag" && test "$(answer -H "If-None-Match: $tag" "$web/tiles/api.segment/$tile")" = 304 \
    || fail "Kachel wird unverändert erneut geschickt"

# Fremde Tabellen, unfertige Dateien und Messwerte dürfen nicht erreichbar sein.
for path in "/tiles/core.segment/$tile" /api/collections/meta.region.json /export/.exports.json.partial \
    /export/.tile-version/ /metrics; do
    if curl -fsS -o /dev/null "$web$path" 2> /dev/null; then fail "Offen: $path"; fi
done

# Nutzung je Seite, Region und Herkunft (ADR 0039). Die Grenzen der Regionen liest der erste Abruf ein.
visit() { curl -fsS -m 10 -o /dev/null -H 'Sec-Fetch-Mode: navigate' "$@"; }
visit -e 'https://www.example.org/pfad?wer=ich' "$web/region.html?name=test"
visit -e "$web/region.html?name=test" "$web/karte.html"
visit "$web/?gebiet=region/test"
visit -r 0- "$web/export/test/segment_test.gpkg"
visit -r 0-9 "$web/export/test/space_test.gpkg"
visit "$web/region.html?name=erfunden"
visit -A 'Googlebot/2.1' "$web/regionen.html"
answer -A 'GPTBot/1.4' "$web/api/" > /dev/null
counts() { docker compose exec -T web wget -qO- http://127.0.0.1:8081/metrics; }
counts > /dev/null
fetch() { curl -fsS -m 10 -o /dev/null -H 'Sec-Fetch-Mode: cors' -H "Sec-Fetch-Site: $1" "$web/tiles/api.segment/$tile"; }
fetch same-origin
fetch cross-site
curl -fsS -o /dev/null -H 'X-Real-IP: 192.0.2.9' "$web/"
counts > "$WORK/counts"
for line in 'visits_total{page="Region",region="test"} 1' 'visits_total{page="Karte",region=""} 1' \
    'visits_total{page="Region",region=""} 1' 'referrals_total{origin="example.org"} 1' \
    'bot_requests_total{bot="Googlebot",rejected="nein"} 1' 'bot_requests_total{bot="GPTBot",rejected="ja"} 1' \
    'referrals_total{origin="direkt"} 2' 'map_tiles_total{region="test"} 1' 'active_addresses 1' \
    'client_requests_total{client="Andere Websites",kind="Kacheln"} 1' \
    'downloads_total{region="test",file="parking_segments.gpkg",complete="ja"} 1' \
    'downloads_total{region="test",file="segment.gpkg",complete="ja"} 1'; do
    grep -qxF "parkraum_$line" "$WORK/counts" || fail "Nicht gezählt: $line"
done
if grep -qE 'erfunden|pfad|page="Regionen"|page="Startseite"|space\.gpkg|(files|history)\.json' "$WORK/counts"; then fail "Zu viel gezählt"; fi

# Limits je Besucher und Sperren für Bots (ADR 0030)
flood=$(curl -sS -Z --parallel-max 50 -H 'X-Real-IP: 192.0.2.1' -D - -o /dev/null "$web/api/?[1-120]" | tr -d '\r')
grep -q '^HTTP/[0-9.]* 429' <<< "$flood" || fail "Die API hat kein Limit"
grep -qi '^retry-after: 10' <<< "$flood" || fail "Retry-After fehlt"
test "$(answer -H 'X-Real-IP: 192.0.2.2' "$web/api/")" = 200 || fail "Limit trifft andere Besucher"
test "$(answer -A 'GPTBot/1.4' "$web/api/")" = 403 || fail "Bot liest die API"
test "$(answer -A 'GPTBot/1.4' "$web/processing.parking_segments.json")" = 403 || fail "Bot liest die alte Schnittstelle"
test "$(answer -A 'GPTBot/1.4' "$web/robots.txt")" = 200 || fail "Bot darf robots.txt nicht lesen"
test "$(answer -A 'l9scan/2.0' "$web/")" = 403 || fail "Scanner nicht gesperrt"
echo "Webserver, Kacheln und API antworten richtig."
