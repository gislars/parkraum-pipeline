# parkraum-pipeline

Berechnet aus [OpenStreetMap](https://www.openstreetmap.org)-Daten, wo in einer Stadt am
Straßenrand geparkt werden kann: Parkstreifen, ihre Kapazität und einzelne Stellplätze.

Neuentwicklung von [osm-parking-processing](https://github.com/osmberlin/osm-parking-processing).
**Stand: Aufbau.** Parken am Fahrbahnrand und separat erfasste Parkflächen funktionieren,
Parkplätze und Garagen abseits der Straße kommen in eigenen Tabellen dazu, ihre Kapazität ist meist
geschätzt. Was schon übernommen ist, steht in [docs/migration.md](docs/migration.md).

## Loslegen

Benötigt werden Docker mit Compose, `make`, `openssl` und [uv](https://docs.astral.sh/uv/).

```bash
make setup
make import FILE=data/neukoelln.osm.pbf
make region ARGS="add neukoelln --bbox 13.41,52.47,13.46,52.495"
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

## Regionen

Gerechnet wird nur innerhalb von Regionen. Neue kommen jederzeit dazu, solange sie im importierten
Bestand liegen; ein neuer Import ist nicht nötig.

```bash
make region ARGS="search Berlin"
make region ARGS="add berlin --relation 62422"
make region ARGS="add altstadt --geojson data/altstadt.geojson"
make region ARGS="list"
make region ARGS="remove altstadt"
```

Der nächste Lauf berechnet die neue Region. Eine einzelne exportiert
`make export ARGS="--region berlin"` nach `output/berlin/`.

## Aktuell bleiben

`make follow` startet einen Dienst, der regelmäßig OSM-Änderungen holt und nur die betroffenen
Kacheln neu berechnet. `make unfollow` beendet ihn. Einmalig geht es mit `make update` und
`make process`.

Die Änderungen kommen voreingestellt von openstreetmap.fr und enthalten nur Deutschland. Für andere
Gebiete die Variable `REPLICATION_SERVER` setzen. Die importierte Datei sollte aktuell sein, denn alle
Änderungen seit ihrem Stand werden nachgeholt.

## Annahmen ändern

Fahrzeugmaße, Straßenbreiten und Abstände stehen in
[parameters.toml](src/parkraum/parameters.toml). Nach einer Änderung das Image mit `make setup`
neu bauen und `make process` ausführen. Alles wird dann neu berechnet, ein neuer Import ist nicht nötig.

## Dokumentation

- [Architektur](docs/architektur.md): Ablauf, Schemas, Fehlerverhalten
- [Datenmodell](docs/datenmodell.md): Tabellen und Spalten der Ausgabe
- [Migration](docs/migration.md): Unterschiede zur alten Pipeline und offene Schritte
- [Entscheidungen](docs/adr/README.md): warum etwas so gebaut ist
- [Changelog](CHANGELOG.md): was sich geändert hat und ob ein neuer Import nötig ist
- [Mitarbeiten](CONTRIBUTING.md) und [Sicherheit](SECURITY.md)

## Lizenz

Code: [AGPL-3.0](LICENSE), wie das Ursprungsprojekt.
Daten: © OpenStreetMap-Mitwirkende, [ODbL](https://opendatacommons.org/licenses/odbl/).
