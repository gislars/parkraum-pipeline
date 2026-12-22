# Architektur

```mermaid
flowchart LR
    pbf[OSM-Datei] -->|osm2pgsql + Lua| osm[(osm)]
    osm -->|SQL-Stufen| build[(build)]
    toml[parameters.toml] --> build
    build -->|Prüfungen bestanden| core[(core)]
    core --> api[(api)]
    core --> legacy[(legacy)]
    api --> export[GeoPackage / GeoJSON]
```

| Schema | Inhalt | Stabil? |
|---|---|---|
| `osm` | Ausgewertete Rohdaten, eine Zeile je Straßenseite | intern |
| `build` | Lauf in Arbeit | intern |
| `core` | Zuletzt veröffentlichte Berechnung (EPSG:25833, Meter) | intern |
| `api` | Öffentliche Views (EPSG:4326) | ja |
| `legacy` | Alte Tabellennamen für den Übergang | bis zur Ablösung |
| `meta` | Läufe und Laufzeiten | intern |

## Stufen

1. `010_road`: Straßen mit gemessener oder angenommener Breite
2. `020_kerb_line`: linke und rechte Bordsteinlinie je Straße
3. `030_junction`: Knoten mit mindestens drei Armen und die Flächen ihrer Straßen
4. `040_cutout`: gesperrte Flächen mit Grund
5. `050_segment`: verbleibende Parkstreifen mit Kapazität
6. `060_space`: ein Punkt je Stellplatz

## Wenn etwas schiefgeht

Gerechnet wird in `build`. Erst wenn alle Stufen und Prüfungen erfolgreich waren, ersetzt eine
Transaktion `core` und die Views. Bei einem Fehler bleibt das alte Ergebnis stehen, `build` bleibt
zur Fehlersuche erhalten, und `parkraum status` zeigt den Grund. Eine Sperre verhindert zwei
gleichzeitige Läufe.
