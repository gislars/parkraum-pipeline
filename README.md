# parkraum-pipeline

Berechnet aus [OpenStreetMap](https://www.openstreetmap.org)-Daten, wo in einer Stadt am
Straßenrand geparkt werden kann: Parkstreifen, ihre Kapazität und einzelne Stellplätze.

Neuentwicklung von [osm-parking-processing](https://github.com/osmberlin/osm-parking-processing).
**Stand: Aufbau.** Parken am Fahrbahnrand funktioniert, separat erfasste Parkflächen, Haltestellen
und Hindernisse fehlen noch. Was schon übernommen ist, steht in [docs/migration.md](docs/migration.md).

## Loslegen

Benötigt werden Docker mit Compose, `make`, `openssl` und [uv](https://docs.astral.sh/uv/).

```bash
make setup
make import FILE=data/neukoelln.osm.pbf
make process
make status
make export
```

Die OSM-Datei legst du vorher in `data/` ab, zum Beispiel von
[Geofabrik](https://download.geofabrik.de/europe/germany/berlin.html). Einen kleinen Ausschnitt
schneidest du mit osmium zu:

```bash
osmium extract -b 13.41,52.47,13.46,52.495 berlin-latest.osm.pbf -o data/neukoelln.osm.pbf
```

Die Ergebnisse liegen als GeoPackage in `output/` und in der Datenbank im Schema `api`
(`127.0.0.1:5440`, Nutzer und Datenbank `parkraum`, Passwort in `.env`).
`make help` zeigt alle Befehle.

## Annahmen ändern

Fahrzeugmaße, Straßenbreiten und Abstände stehen in
[parameters.toml](src/parkraum/parameters.toml). Nach einer Änderung das Image mit `make setup`
neu bauen und `make process` ausführen; ein neuer Import ist nicht nötig.

## Dokumentation

- [Architektur](docs/architektur.md): Ablauf, Schemas, Fehlerverhalten
- [Datenmodell](docs/datenmodell.md): Tabellen und Spalten der Ausgabe
- [Migration](docs/migration.md): Unterschiede zur alten Pipeline und offene Schritte
- [Entscheidungen](docs/adr/README.md): warum etwas so gebaut ist
- [Mitarbeiten](CONTRIBUTING.md) und [Sicherheit](SECURITY.md)

## Lizenz

Code: [AGPL-3.0](LICENSE), wie das Ursprungsprojekt.
Daten: © OpenStreetMap-Mitwirkende, [ODbL](https://opendatacommons.org/licenses/odbl/).
