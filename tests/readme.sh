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

export COMPOSE_PROJECT_NAME=parkraum-readme DB_PORT=5449 WEB_PORT=8099
export COMPOSE_FILE=compose.yaml:tests/compose.readme.yaml
copy=$(mktemp -d -t parkraum-readme.XXXXXX)
git ls-files -co --exclude-standard | while IFS= read -r file; do
    if test -f "$file"; then cp --parents "$file" "$copy"; fi
done
cp "$source" "$copy/data/"
cd "$copy"
echo "Kopie: $copy"
trap 'docker compose --profile web down > /dev/null 2>&1' EXIT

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
for path in / /app.mjs /common.mjs /regionen.html /regionen.mjs /region.html /region.mjs /maplibre/maplibre-gl.mjs /index.json /processing.parking_segments.json \
    "/processing.parking_segments,processing.parking_segments_label/$tile" "/processing.parking_poly/$tile" \
    "/processing.boundaries_stats/$tile" "/${buffers#,}/$tile" "/tiles/api.segment/$tile" /tiles/ \
    /api/api.html "/api/collections/api.segment/items.json?limit=1" \
    "/api/functions/api.search_street/items.json?query=a" \
    "/api/collections/api.statistics/items.json?limit=1&transform=ST_PointOnSurface" /export/exports.json \
    /export/neukoelln/parking_segments_neukoelln.gpkg /export/neukoelln/region_neukoelln.geojson; do
    head=$(curl -fsS -m 30 -D - -o /dev/null "http://localhost:$WEB_PORT$path") || { echo "Scheitert: $path"; exit 1; }
    test "$(grep -ci '^access-control-allow-origin: \*' <<< "$head")" = 1 || { echo "CORS falsch: $path"; exit 1; }
done
# Fremde Tabellen dürfen nicht erreichbar sein.
for path in "/tiles/core.segment/$tile" /api/collections/meta.region.json /export/.exports.json.partial; do
    if curl -fsS -o /dev/null "http://localhost:$WEB_PORT$path" 2> /dev/null; then echo "Offen: $path"; exit 1; fi
done
echo "Anleitung funktioniert."
