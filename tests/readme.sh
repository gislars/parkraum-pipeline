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
# Belegte Ports sofort melden: Sonst scheitert der Lauf erst nach Minuten und räumt fremde Container ab.
for port in "$DB_PORT" "$WEB_PORT"; do
    if (exec 3<> "/dev/tcp/127.0.0.1/$port") 2> /dev/null; then echo "Port $port ist schon belegt"; exit 1; fi
done
copy=$(mktemp -d -t parkraum-readme.XXXXXX)
git ls-files -co --exclude-standard | while IFS= read -r file; do
    if test -f "$file"; then cp --parents "$file" "$copy"; fi
done
cp "$source" "$copy/data/"
cd "$copy"
echo "Kopie: $copy"
trap 'docker compose --profile web down --volumes > /dev/null 2>&1' EXIT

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

# Was Webserver und API genau liefern, prüft tests/web.sh.
for path in / /karte.html "/api/collections/api.segment/items.json?limit=1" /export/exports.json; do
    curl -fsS -m 10 -o /dev/null "http://localhost:$WEB_PORT$path" || { echo "Scheitert: $path"; exit 1; }
done
echo "Anleitung funktioniert."
