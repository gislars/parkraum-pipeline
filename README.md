# parkraum-pipeline

Berechnet aus [OpenStreetMap](https://www.openstreetmap.org)-Daten, wo in einer Stadt am
Straßenrand geparkt werden kann: Parkstreifen, ihre Kapazität und einzelne Stellplätze.

Neuentwicklung von [osm-parking-processing](https://github.com/osmberlin/osm-parking-processing).
**Stand: Aufbau.** Parken am Fahrbahnrand und separat erfasste Parkflächen funktionieren,
Parkplätze und Garagen abseits der Straße kommen in eigenen Tabellen dazu, ihre Kapazität ist meist
berechnet. Was sich beim Umstieg ändert, steht in [docs/migration.md](docs/migration.md).

## Loslegen

Benötigt werden Docker mit Compose, `make`, `openssl` und [uv](https://docs.astral.sh/uv/).

```bash
make setup
make import FILE=data/neukoelln.osm.pbf
make region ARGS="add neukoelln --bbox 13.41,52.47,13.46,52.495"
make process
make status
make export
make downloads
make serve
```

Die OSM-Datei legst du vorher in `data/` ab, zum Beispiel von
[Geofabrik](https://download.geofabrik.de/europe/germany/berlin.html). Einen kleinen Ausschnitt
schneidest du mit osmium zu:

```bash
osmium extract -b 13.41,52.47,13.46,52.495 berlin-latest.osm.pbf -o data/neukoelln.osm.pbf
```

Die Ergebnisse liegen als GeoPackage in `output/` und in der Datenbank im Schema `api`
(`127.0.0.1:5440`, Nutzer und Datenbank `parkraum`, Passwort in `.env`).
Die Statistik je Region und Verwaltungsgebiet gibt es dort auch als Tabelle (`statistics.xlsx` und
`statistics.csv`), `make statistics` zeigt sie im Terminal. `make help` zeigt alle Befehle.

## Karte, API und Downloads

`make serve` startet einen Webserver auf <http://localhost:8080>, `make unserve` beendet ihn:

| Adresse | Inhalt |
|---|---|
| `/` | Startseite: worum es geht, wie gerechnet wird, Wege zu Regionen, Karte und Daten |
| `/regionen.html` | Alle Regionen auf einer Karte und als Tabelle |
| `/region.html?name=berlin` | Statistik einer Region mit Bezirken und Stadtteilen, Downloads |
| `/karte.html` | Karte mit Suche, Filtern und Luftbild, Stellplätze im Ausschnitt oder je Gebiet, passender API-Aufruf |
| `/api/` | API nach OGC API Features mit Dokumentation (`/api/api.html`) und Kartenansicht |
| `/tiles/` | Vektorkacheln mit Vorschau, zum Beispiel `/tiles/api.segment/{z}/{x}/{y}.pbf` |
| `/export/` | Dateien je Region, geschrieben von `make downloads` |
| `/processing.*`, `/index.json` | Alte Schnittstelle von vts.mapwebbing.eu ([ADR 0021](docs/adr/0021-webserver.md)) |

Die API filtert nach Ausschnitt und Spalten:

```bash
curl "http://localhost:8080/api/collections/api.segment/items.json?bbox=13.42,52.47,13.44,52.49&management=free"
```

Neue Anwendungen nutzen `api`, was dort steht, beschreibt das [Datenmodell](docs/datenmodell.md).
Bei vielen Regionen schreibt `make downloads ARGS="--jobs 2"` zwei davon gleichzeitig.
Der Webserver ist nur auf dem eigenen Rechner erreichbar. Was für den Betrieb im Internet dazukommt, steht
unter [Sicherheit](SECURITY.md).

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
`make export ARGS="--region berlin"` nach `output/berlin/`. Die Daten tragen dort den Namen der Region, etwa
`segment_berlin.gpkg`. Quelle, Lizenz und Datenstand stehen in den Dateien und in `QUELLE.txt`.

## Aktuell bleiben

`make follow` startet einen Dienst, der einmal am Tag OSM-Änderungen holt, nur die betroffenen Kacheln neu
berechnet und danach Statistik und Downloads erneuert. Er fragt um 1:00 Uhr UTC nach, um 2:30 und 4:00 Uhr nur, wenn
die Änderungen des Tages vorher noch fehlten, jeweils bis zu 5 Minuten früher oder später. Die Uhrzeiten stehen als
`FOLLOW_AT` in `.env`, mit mindestens 30 Minuten Abstand, die Stunden zwischen zwei Downloads als `DOWNLOADS_EVERY`.
Beim Start rechnet der Dienst nur, was noch wartet. `make unfollow` beendet ihn. Einmalig geht es mit `make update`,
`make process` und `make downloads`.

Die Änderungen kommen voreingestellt einmal am Tag von Geofabrik und umfassen ganz Deutschland. Wer nur einen Teil
importiert hat, setzt `REPLICATION_SERVER` in `.env` auf die Adresse für dieses Gebiet, für Berlin zum Beispiel
`https://download.geofabrik.de/europe/germany/berlin/updates`. Sonst sammeln sich fremde Daten an. Die
importierte Datei darf höchstens etwa drei Monate alt sein, ältere Änderungen gibt es dort nicht mehr.

Fehlen die Änderungen auch beim letzten Versuch, kommen sie in der folgenden Nacht mit.

## Verlauf der Erfassung

Auf der Seite einer Region zeigt ein Diagramm, wie sich die Erfassung seit 2021 entwickelt hat. Die Vergangenheit wird
einmal eingelesen, danach schreibt `make follow` sie fort:

1. Mit einem OSM-Konto bei [Geofabrik](https://osm-internal.download.geofabrik.de/) die Datei mit der Endung
   `.osh.pbf` für das Gebiet laden und in `data/` ablegen. Sie enthält Namen von Mappern: nicht weitergeben.
2. `make history FILE=data/berlin-internal.osh.pbf` ausführen, für einzelne Regionen mit `ARGS="--region berlin"`.
   Aus der Datei für ganz Deutschland braucht das je Region rund 7,5 GB Arbeitsspeicher und gut zwei Minuten.
3. `make downloads` ausführen, dann erscheint das Diagramm. Die Datei wird nicht mehr gebraucht.

Hat der Server dafür zu wenig Speicher, auf einem anderen Rechner mit denselben Regionen einlesen und nur das Ergebnis
übertragen: dort `make history-save`, die Datei `output/history.csv` nach `data/` auf dem Server kopieren und dort
`make history-load FILE=data/history.csv` ausführen. Auch als Sicherung geeignet, denn die Vergangenheit lässt sich aus
dem laufenden Bestand nicht neu berechnen.

Eine später hinzugefügte Region braucht einen eigenen Durchgang ([ADR 0027](docs/adr/0027-verlauf.md)).

## Überwachen

`make health` prüft einmal, ob Daten und Downloads aktuell sind, Webserver, API und Kacheln antworten und die
Festplatte Platz hat. Erwartet werden also `make follow` und `make serve`. `make monitor` startet einen Dienst, der
das alle 5 Minuten tut, `make unmonitor` beendet ihn.

Damit jemand davon erfährt, auch wenn der ganze Server ausfällt, meldet er sich bei einem externen Dienst:

1. Bei [healthchecks.io](https://healthchecks.io) oder einer eigenen Installation davon einen Check anlegen, mit
   5 Minuten Takt (Period) und 20 Minuten Spielraum (Grace), und dort den Weg für den Alarm einrichten, etwa E-Mail.
2. Die Adresse als `HEALTHCHECK_URL` in `.env` eintragen und `make monitor` ausführen.
3. Zur Probe `make unmonitor`: Nach spätestens 25 Minuten muss der Alarm ankommen. Danach `make monitor`.

Nach einem Fehler kommt der Alarm nach drei gescheiterten Prüfungen in Folge. Hinweise, etwa auf gescheiterte Kacheln,
lösen keinen aus. Ist die Website öffentlich, gehört eine Prüfung ihrer Adresse und ihres Zertifikats von außen dazu
([ADR 0026](docs/adr/0026-monitoring.md)).

### Diagramme

`make metrics` startet zusätzlich Prometheus und Grafana, `make unmetrics` beendet sie. Vorher einmal `make serve`
ausführen, damit der Webserver mitzählt. Den Port legt `GRAFANA_PORT` in `.env` fest. Auf <http://localhost:3000> gibt es
fünf Dashboards, oben auf jeder Seite verlinkt:

| Dashboard | Zeigt |
|---|---|
| Parkraum | Prüfungen, Datenstand, Anfragen und Antwortzeiten der Website, Dauer der Aktualisierung je Schritt |
| Ergebnis und Hinweise | Stellplätze je Region und ihre Änderung zum Vortag, offene, neue und erledigte Hinweise |
| PostgreSQL | Verbindungen, Speicher, Sperren, größte Tabellen, OSM-Daten außerhalb der Regionen und aufwendigste Abfragen |
| Server | Prozessor, Arbeitsspeicher, Festplatte, Netzwerk und Verbrauch je Container |
| Nutzung | Aufrufe je Seite und Region, Downloads je Datei, verweisende Websites, Bots und ihre Last |

Neue und erledigte Hinweise zählen ab dem ersten Lauf von `make process` oder `make follow`
([ADR 0041](docs/adr/0041-dashboards-und-hinweise.md)).

Ausstehende Updates und einen nötigen Neustart zeigt „Server“ unter Ubuntu und Debian mit dieser Zeile in `crontab -e`, Pfad
angepasst:

```
17 * * * * /pfad/zu/parkraum-pipeline/monitoring/server.sh
```

Die Nutzung zählt der Webserver ohne Cookies, die Messwerte enthalten keine IP-Adressen. Was trotzdem in die
Datenschutzerklärung gehört, steht in [SECURITY.md](SECURITY.md) ([ADR 0039](docs/adr/0039-nutzung.md)).

Grafana ist nur auf dem Server selbst erreichbar. Vom eigenen Rechner geht es mit einem SSH-Tunnel, solange dieser
Befehl läuft:

```bash
ssh -N -L 3000:localhost:3000 mein-server
```

Mit `PROMETHEUS_URL=http://prometheus:9090` in `.env` und erneutem `make metrics` meldet der Prüfdienst auch Alarme von
dort: viele Fehler, knapper Arbeitsspeicher, eine bald volle Festplatte, Container in Neustartschleife, eine nicht
erreichbare öffentliche Adresse oder ein Zertifikat, das bald abläuft ([ADR 0029](docs/adr/0029-diagramme.md)).

## Annahmen ändern

Fahrzeugmaße, Straßenbreiten und Abstände stehen in
[parameters.toml](src/parkraum/parameters.toml). Nach einer Änderung das Image mit `make setup`
neu bauen und `make process` ausführen. Alles wird dann neu berechnet, ein neuer Import ist nicht nötig.

## Dokumentation

- [Konzept](docs/konzept.md): Ziel, Berechnung und Aufbau der Website, ohne Vorwissen verständlich
- [Methodik](docs/methodik.md): wie die Stellplätze berechnet werden, verständlich erklärt
- [Architektur](docs/architektur.md): Ablauf, Schemas, Fehlerverhalten
- [Datenmodell](docs/datenmodell.md): Tabellen und Spalten der Ausgabe
- [Migration](docs/migration.md): Umstieg von der alten Pipeline und was sich dabei ändert
- [Entscheidungen](docs/adr/README.md): warum etwas so gebaut ist
- [Changelog](CHANGELOG.md): was sich geändert hat und ob ein neuer Import nötig ist
- [Mitarbeiten](CONTRIBUTING.md) und [Sicherheit](SECURITY.md)

## Lizenz

Code: [AGPL-3.0](LICENSE), wie das Ursprungsprojekt.
Daten: © OpenStreetMap-Mitwirkende, [ODbL](https://opendatacommons.org/licenses/odbl/).
