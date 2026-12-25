#!/usr/bin/env bash
# Führt die Schritte unter „Loslegen“ im README wirklich aus: in einer Kopie des
# Projekts mit eigener Datenbank im Arbeitsspeicher, damit nichts Vorhandenes
# berührt wird. Die Kopie (wenige MB) bleibt zum Nachsehen im Temp-Ordner.
set -euo pipefail
cd "$(dirname "$0")/.."

source=data/neukoelln.osm.pbf
test -f "$source" || { echo "$source fehlt, siehe README"; exit 1; }
steps=$(awk '/^## /{here = $0 == "## Loslegen"} here && /^```/{if (code) exit; code = 1; next} code' README.md)
test -n "$steps" || { echo "Im README fehlt der Befehlsblock unter Loslegen"; exit 1; }

export COMPOSE_PROJECT_NAME=parkraum-readme DB_PORT=5449 WEB_PORT=8099 GRAFANA_PORT=3099
export COMPOSE_FILE=compose.yaml:tests/compose.readme.yaml
copy=$(mktemp -d -t parkraum-readme.XXXXXX)
git ls-files -co --exclude-standard | while IFS= read -r file; do
    if test -f "$file"; then cp --parents "$file" "$copy"; fi
done
cp "$source" "$copy/data/"
cd "$copy"
echo "Kopie: $copy"
trap 'docker compose --profile web --profile metrics down --volumes > /dev/null 2>&1' EXIT

while IFS= read -r step; do
    echo "== $step"
    # Ohne Eingabe, sonst liest docker die folgenden Schritte mit.
    if ! bash -c "$step" < /dev/null > step.log 2>&1; then
        tail -n 20 step.log
        echo "Schritt aus dem README gescheitert: $step"
        exit 1
    fi
done <<< "$steps"

for table in segment space kerb_line parking_lot parking_entrance statistics; do
    test -s "output/$table.gpkg" || { echo "Export fehlt: output/$table.gpkg"; exit 1; }
done

# Alle Adressen, die der Webserver verspricht: die neuen und die der alten Anwendungen.
buffers=$(for name in amenity_parking_points amenity_parking_poly driveways highways kerb_intersections \
    obstacle pedestrian_crossings pt_bus pt_tram ramps; do printf ',processing.buffer_%s' "$name"; done)
tile=15/17606/10752.pbf
for path in / /rechenbeispiel.svg /karte.html /app.mjs /common.mjs /regionen.html /regionen.mjs /region.html /region.mjs /history.mjs /maplibre/maplibre-gl.mjs /index.json /processing.parking_segments.json \
    "/processing.parking_segments,processing.parking_segments_label/$tile" "/processing.parking_poly/$tile" \
    "/processing.boundaries_stats/$tile" "/${buffers#,}/$tile" "/tiles/api.segment/$tile" /tiles/ \
    /api/api.html "/api/collections/api.segment/items.json?limit=1" \
    "/api/functions/api.search_street/items.json?query=a" \
    "/api/collections/api.statistics/items.json?limit=1&transform=ST_PointOnSurface" /export/exports.json \
    /export/neukoelln/parking_segments_neukoelln.gpkg /export/neukoelln/region_neukoelln.geojson \
    /export/neukoelln/history.json; do
    head=$(curl -fsS -m 30 -D - -o /dev/null "http://localhost:$WEB_PORT$path") || { echo "Scheitert: $path"; exit 1; }
    test "$(grep -ci '^access-control-allow-origin: \*' <<< "$head")" = 1 || { echo "CORS falsch: $path"; exit 1; }
done
# Listen und Filter hängen an den Bibliotheken der selbst gebauten API (ADR 0031).
features="http://localhost:$WEB_PORT/api/collections/api.segment/items.json"
curl -fsS "$features?limit=1" | grep -q '"restrictions":\[' || { echo "Die API liefert Listen in falscher Form"; exit 1; }
curl -fsS "$features?limit=1&filter=length_m%20%3E%2010" | grep -q '"type":"Feature"' || { echo "CQL-Filter scheitert"; exit 1; }
curl -fsS "http://localhost:$WEB_PORT/api/api.json" | grep -q '"openapi":"3' || { echo "Beschreibung der API fehlt"; exit 1; }
# Gespeicherte Kacheln gelten, bis sich ihre Daten ändern. Neue Kennzahlen betreffen nur deren Kacheln.
tile_url() { echo "http://localhost:$WEB_PORT/tiles/$1/$tile"; }
tile_status() { curl -sS -o /dev/null -w '%{http_code}' -H "If-None-Match: $2" "$(tile_url "$1")"; }
# Ohne die Stunde am Ende, die unabhängig von den Daten wechselt
tile_tag() { curl -fsS -D - -o /dev/null "$(tile_url "$1")" | tr -d '\r' | sed -n 's/^etag: //Ip'; }
tile_version() { tile_tag "$1" | sed 's/\.[0-9]*"$//'; }
tag=$(tile_tag api.segment)
test -n "$tag" && test "$(tile_status api.segment "$tag")" = 304 || { echo "Kachel wird unverändert erneut geschickt"; exit 1; }
segments=$(tile_version api.segment) statistics=$(tile_version api.statistics)
make statistics > step.log 2>&1 < /dev/null || { tail -n 20 step.log; exit 1; }
test "$(tile_version api.segment)" = "$segments" || { echo "Unveränderte Kacheln werden verworfen"; exit 1; }
test "$(tile_version api.statistics)" != "$statistics" || { echo "Nach neuen Kennzahlen kommen alte Kacheln"; exit 1; }
# Die Prüfung erreicht Webserver, API und Kacheldienst. Ohne make follow fehlt nur ein Durchgang.
health=$(make health 2>&1 < /dev/null) && { echo "Fehlender Durchgang fällt nicht auf"; exit 1; }
for name in Startseite API Kachel Downloads Warteschlange; do
    grep -q "^ok  *$name:" <<< "$health" || { echo "Prüfung falsch: $name"; echo "$health"; exit 1; }
done
grep -q "^PROBLEM  *Aktualisierung:" <<< "$health" || { echo "$health"; exit 1; }
# Fremde Tabellen dürfen nicht erreichbar sein.
for path in "/tiles/core.segment/$tile" /api/collections/meta.region.json /export/.exports.json.partial /export/.tile-version/; do
    if curl -fsS -o /dev/null "http://localhost:$WEB_PORT$path" 2> /dev/null; then echo "Offen: $path"; exit 1; fi
done
# Limits je Besucher und Sperren für Bots (ADR 0030)
web="http://localhost:$WEB_PORT"
answer() { curl -sS -o /dev/null -w '%{http_code}' "$@"; }
flood() { # Adresse des Besuchers, Pfad: wie oft 120 gleichzeitige Anfragen abgewiesen werden
    local header=(); test -z "$1" || header=(-H "X-Real-IP: $1")
    curl -sS -Z --parallel-max 50 "${header[@]}" -o /dev/null -w '%{http_code}\n' "$web$2?[1-120]" | grep -c 429 || true
}
test "$(flood 192.0.2.1 /api/)" -gt 0 || { echo "Die API hat kein Limit"; exit 1; }
test "$(answer -H 'X-Real-IP: 192.0.2.2' "$web/api/")" = 200 || { echo "Limit trifft andere Besucher"; exit 1; }
test "$(flood 192.0.2.3 /)" = 0 || { echo "Limit für Seiten zu streng"; exit 1; }
test "$(flood '' /api/)" = 0 || { echo "Limit ohne X-Real-IP"; exit 1; }
# Bei IPv6 zählt das ganze Netz, auch verkürzt geschrieben.
# Allein kämen vom zweiten Rechner rund 60 durch, das Kontingent hat aber schon der erste verbraucht.
flood 2001:db8:1:2::1 /api/ > /dev/null
test "$(flood 2001:db8:1:2:3::4 /api/)" -gt 80 || { echo "IPv6-Netz nicht erkannt"; exit 1; }
test "$(answer -H 'X-Real-IP: 2001:db8:1:3::1' "$web/api/")" = 200 || { echo "Fremdes IPv6-Netz begrenzt"; exit 1; }
retry=$(curl -sS -Z --parallel-max 50 -H 'X-Real-IP: 192.0.2.4' -D - -o /dev/null "$web/api/?[1-120]")
grep -qi '^retry-after: 10' <<< "$retry" || { echo "Retry-After fehlt"; exit 1; }
# Viele Besucher zugleich: Die Obergrenze für alle greift, eigene Prüfungen kommen durch, danach ist alles wie vorher.
crowd=()
for number in $(seq 1 150); do
    crowd+=(-sS -o /dev/null -w '%{http_code}\n' -H "X-Real-IP: 198.51.100.$number"
        "$web/api/collections/api.segment/items.json?limit=10000" --next)
done
curl -Z --parallel-immediate --parallel-max 150 "${crowd[@]}" -sS -o /dev/null -w 'eigene %{http_code}\n' "$web/api/" > crowd.log
grep -q '^503' crowd.log && grep -q '^200' crowd.log && ! grep -q '^429' crowd.log \
    || { echo "Obergrenze für alle falsch"; sort crowd.log | uniq -c; exit 1; }
grep -q '^eigene 200' crowd.log || { echo "Obergrenze trifft eigene Prüfungen"; exit 1; }
test "$(answer -H 'X-Real-IP: 198.51.100.200' "$web/api/")" = 200 || { echo "Obergrenze bleibt hängen"; exit 1; }
test "$(answer -A 'GPTBot/1.4' "$web/api/")" = 403 || { echo "Bot liest die API"; exit 1; }
test "$(answer -A 'GPTBot/1.4' "$web/processing.parking_segments.json")" = 403 || { echo "Bot liest die alte Schnittstelle"; exit 1; }
for path in / /robots.txt; do
    test "$(answer -A 'GPTBot/1.4' "$web$path")" = 200 || { echo "Bot darf nicht lesen: $path"; exit 1; }
done
test "$(answer -A 'l9scan/2.0' "$web/")" = 403 || { echo "Scanner nicht gesperrt"; exit 1; }
monitoring/server.sh
echo "== make metrics"
make metrics > step.log 2>&1 < /dev/null || { tail -n 20 step.log; exit 1; }
echo "parkraum-scan 0" > output/bans.txt
python3 tests/dashboard.py "http://localhost:$GRAFANA_PORT"
if curl -fsS -o /dev/null "http://localhost:$WEB_PORT/metrics" 2> /dev/null; then echo "Offen: /metrics"; exit 1; fi
echo "Anleitung funktioniert."
