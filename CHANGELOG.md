# Changelog

Was sich für Nutzer der Daten und der Befehle ändert, Neuestes zuerst. Aufbau nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/). Warum etwas so entschieden wurde, steht in den
[ADRs](docs/adr/README.md), Unterschiede zur alten Pipeline in der [Migration](docs/migration.md).

## Unveröffentlicht

## 0.5.0 – 2027-01-02

### Hinzugefügt
- **Dashboard „Nutzung“** in Grafana: Aufrufe je Seite und Region, Downloads je Datei, Herkunft sowie Bots und ihre Last,
  ohne Cookies und ohne IP-Adressen in den Messwerten ([ADR 0039](docs/adr/0039-nutzung.md)).
- **Dashboards „Ergebnis und Hinweise“ und „PostgreSQL“:** Stellplätze je Region im Vergleich zum Vortag, neue und
  erledigte Hinweise zu OSM-Daten, Zustand der Datenbank, ihre aufwendigsten Abfragen und OSM-Daten außerhalb der
  Regionen. Die Datenbank startet dafür beim nächsten `make up` einmal neu
  ([ADR 0041](docs/adr/0041-dashboards-und-hinweise.md)).
- **Karte:** Der Link zu einer Ansicht öffnet auch das ausgewählte Objekt. Das Fenster nennt die Kennung in OSM, und Pfeile
  zeigen die Zeichenrichtung des Ways, damit links und rechts erkennbar sind.

### Geändert
- **Stellplätze je Straße:** Ein Abschnitt geht weiter, wo zwischen zwei Kreuzungen nur Straßentyp oder Einbahnrichtung
  wechselt. `highway` nennt dann den längsten Typ, neu ist `is_highway_mixed`. Auch Wendestellen, Mittelinseln und die
  Teilung in zwei Fahrbahnen trennen nicht mehr. Kurze Stücke ohne Stellplätze quer über den Mittelstreifen zählen zur
  Kreuzung. Einige Kennungen ändern sich
  ([ADR 0042](docs/adr/0042-strassenabschnitte.md)).
- **Parkflächen ohne `orientation`** zählen ab 3,5 m Tiefe nicht mehr längs, sondern wie am Way eingetragen, sonst quer. Der
  Hinweis „Parkfläche sehr tief fürs Längsparken“ erscheint auch an kurzen Flächen
  ([ADR 0043](docs/adr/0043-fehlende-ausrichtung.md)).
- **`make follow`** fragt zu festen Uhrzeiten nach OSM-Änderungen, voreingestellt ab 1:00 Uhr UTC mit höchstens drei
  Versuchen. In `.env` ersetzt `FOLLOW_AT` das bisherige `FOLLOW_INTERVAL`
  ([ADR 0024](docs/adr/0024-taegliche-aenderungen.md)).

## 0.4.0 – 2027-01-01

### Hinzugefügt
- **Hinweis „Parkfläche doppelt erfasst“** (`area_duplicated`), wenn Parkflächen an der Straße übereinanderliegen.
- **Hinweis „Parkfläche sehr tief fürs Längsparken“** (`area_too_deep`), wenn eine als längs erfasste Fläche mindestens
  4 m tief ist.
- **Schätzung aus OSM:** Hat eine Parkfläche oder ein Parkplatz kein `capacity`, aber `est_capacity`, zählt dieser Wert.
  `capacity_source` ist dann `tag_estimated`. Dafür ist ein neuer Import nötig.

### Geändert
- **Stellplätze eingezeichneter Parkflächen** werden aus Fläche, Tiefe und beim Schrägparken aus dem Winkel berechnet. In
  Berlin sind es dort 1,9 % mehr, und die Zahl stimmt öfter
  ([ADR 0040](docs/adr/0040-stellplaetze-der-parkflaechen.md)).
- **Übereinanderliegende Parkflächen** an der Straße zählen nur noch einmal: die einzelnen Teile, sonst die jüngere.
- **Hinweis „Anzahl weicht von der Berechnung ab“** nur noch, wenn so eng oder so weit niemand parkt.

## 0.3.0 – 2026-12-29

### Hinzugefügt
- **Straßennetz mit Parkdaten** in den Downloads: `street_network_<Region>.gpkg` enthält Stellplätze je Straße von
  Kreuzung zu Kreuzung und je Straßenseite, mit Stilen für QGIS ([ADR 0037](docs/adr/0037-strassennetz.md)).
- **Stellplätze je Straße:** Die Karte zeigt sie auf Wunsch von Kreuzung zu Kreuzung, auch als Zahl. API und Kacheln
  haben dafür `api.street_section`. Namen und Spalten sind vorläufig.

### Geändert
- **Schräge Parkflächen:** Streifen und berechnete Stellplätze richten sich nach der Kante an der Straße. Benachbarte
  Flächen überlappen sich dadurch kaum noch ([ADR 0035](docs/adr/0035-schraege-parkflaechen.md)).
- **Parkflächen quer zur Straße** oder über deren Ende hinaus zählen mit ihrer ganzen Länge statt nur mit dem Stück am
  Bordstein ([ADR 0036](docs/adr/0036-laenge-der-parkflaechen.md)).
- **Form der Parkflächen:** Einschnitte und spitze Enden zählen nicht mehr als Parkraum, unter 1,4 m Tiefe gibt es keinen
  berechneten Stellplatz. Neue Hinweise zu OSM-Daten melden sehr schmale Flächen und eine erfasste Anzahl, die deutlich
  abweicht ([Beschreibung mit Bildern](docs/parkflaechen.md)).

## 0.2.0 – 2026-12-27

### Hinzugefügt
- **Hinweise zu OSM-Daten** als Ebene auf der Karte. `api.tag_issue` hat dafür einen Punkt `geom` und ist jetzt auch
  über API und Kacheln abrufbar. Der Code `charging_without_space` entfällt.
- **Straßenname an Parkflächen:** `street:name` hilft bei der Zuordnung zur Straße. Passt der Name nicht, steht das in
  den Hinweisen. Dafür ist ein neuer Import nötig.
- **Hinweise abarbeiten:** Die Karte öffnet Hinweise zu OSM-Daten in iD oder JOSM und gibt sie gesammelt an JOSM oder als
  GPX-Datei weiter.
- **Karte mit der Tastatur bedienen:** Ein Fadenkreuz in der Kartenmitte zeigt die Auskunft und zeichnet Flächen.
  Eckpunkte lassen sich auch ohne Ziehen verschieben.
- **Stil für QGIS:** Die Kartendateien der Downloads öffnen sich in QGIS in den Farben der Website.

### Geändert
- **Reststücke:** Die Karte zeigt einzelne Abschnitte nicht mehr, auf die kein Fahrzeug passt. In `api.segment` sind sie
  mit `is_remnant` gekennzeichnet.
- **Straßenbreite:** Ohne `width` gelten Wohnstraßen und alle übrigen als 8 statt 11 m breit, `primary`, `secondary`
  und `tertiary` als 11 statt 17, 15 und 13 m. Die Parkstreifen liegen dort näher an der Straßenmitte.
- **Farben der Karte:** Auch bei Farbfehlsichtigkeit zu unterscheiden. Streifen ohne bekannte Regelung sind dunkel
  gestrichelt statt grau.
- **Betreiber:** `operator_type` in `api.segment` nennt bei Parkflächen und einzelnen Stellplätzen deren eigenen
  Betreiber, sonst wie bisher den der Straße. Dafür ist ein neuer Import nötig.
- **Zufahrten:** Vor Feldwegen, Feuerwehrzufahrten und Gehwegen mit Freigabe für Kfz bleiben 4 m frei. Dafür ist ein
  neuer Import nötig.
- **Einseitiges Längsparken:** Der Bordstein liegt meist gleich weit von der Straßenmitte entfernt wie gegenüber
  ([ADR 0008](docs/adr/0008-fahrgasse.md)).
- **Lage der Parkstreifen:** An Gabelungen in zwei Richtungsfahrbahnen und neben geraden Parkflächen liegen sie parallel
  zur Straße ([ADR 0032](docs/adr/0032-richtungsfahrbahnen.md), [ADR 0033](docs/adr/0033-richtung-der-parkflaechen.md)).
- **Unplausible Kapazität:** Über 500 Stellplätze je Straßenseite oder Parkfläche gelten als Tippfehler und werden
  geschätzt ([ADR 0006](docs/adr/0006-kapazitaet.md)).
- **Prüfdienst:** `make monitor` meldet sich mit einer eigenen Rolle an, die nur liest.
- **Plätze nur für andere Fahrzeuge als Pkw**, etwa für Einsatzfahrzeuge oder Busse, gelten in `parking_rule` als
  `reserved` statt als kostenlos oder unbekannt. Ebenso Kundenparkplätze und private Plätze mit Höchstparkdauer.
  Dafür ist ein neuer Import nötig.

### Behoben
- **Parkflächen an Zufahrten:** Eingezeichnete Flächen fehlten dort und zählen jetzt mit
  ([ADR 0009](docs/adr/0009-parkflaechen.md)).
- **Richtungsfahrbahnen:** Wo sich eine Straße in zwei Fahrbahnen teilt, wurde wie an einer Kreuzung Platz freigehalten
  ([ADR 0007](docs/adr/0007-kreuzungen.md)).
- **Tiefgaragen:** Parkflächen unter der Erde (`level` negativ, `location=underground`) zählen nicht mehr als Parken am
  Straßenrand.
- **Haltestellen:** An U-Bahnhöfen blieb oft die falsche Straßenseite frei, weil der Bahnsteig unter der Straße als
  Bussteig galt. Dafür ist ein neuer Import nötig.

## 0.1.0 – 2026-12-26

Die erste veröffentlichte Version.

### Hinzugefügt
- **Straßenrand:** Parkstreifen, Kapazität und Stellplätze. Kreuzungen, Zufahrten, Querungen,
  [Haltestellen](docs/adr/0011-haltestellen.md) und [Hindernisse](docs/adr/0012-hindernisse.md) bleiben frei, die
  Flächen stehen mit Grund in `api.cutout`. [Separate Parkflächen](docs/adr/0009-parkflaechen.md),
  [einzelne Stellplätze](docs/adr/0016-einzelne-stellplaetze.md) und
  [versetztes Parken](docs/adr/0017-versetztes-parken.md) sind berücksichtigt.
- **Kreuzungen und Wendeplätze:** 8 m frei vor Kreuzungen mit Radweg, dazu Wendekreise und Wendeschleifen
  ([ADR 0028](docs/adr/0028-radwege-und-wendeplaetze.md)).
- **Mobilitätsstationen** auf der Fahrbahn zählen als Hindernis
  ([ADR 0012](docs/adr/0012-hindernisse.md)).
- **Abseits der Straße:** Parkplätze und Garagen in `api.parking_lot`, Einfahrten in `api.parking_entrance`, getrennt
  gezählt ([ADR 0015](docs/adr/0015-parkplaetze.md)).
- **Parkregeln** als Klassen in `api.segment`: Bewirtschaftung, Einschränkungen und Zugang
  ([ADR 0014](docs/adr/0014-parkregeln.md)). Reservierte Plätze gelten nicht als kostenlos, Ladesäulen reservieren die
  Plätze neben sich ([ADR 0022](docs/adr/0022-ladesaeulen.md)).
- **Statistik** je Region und Verwaltungsgebiet in `api.statistics`, auch als Excel und CSV. `is_comparable` nennt
  Gebiete, die für Vergleiche gut genug erfasst sind ([ADR 0020](docs/adr/0020-statistik.md)).
- **Website** mit `make serve`: Startseite, Regionen mit Statistik, Karte, Vektorkacheln, API und Downloads. Die Karte
  zählt je Gebiet, Ausschnitt oder gezeichneter Fläche, filtert und findet Straßen. Als Hintergrund gibt es auch
  Luftbilder, passend zur Region ([ADR 0021](docs/adr/0021-webserver.md)).
- **Regionen**, die jederzeit dazukommen können ([ADR 0010](docs/adr/0010-regionen.md)).
- **Aktualisierung** einmal am Tag mit `make follow`: OSM-Änderungen von Geofabrik, Karte, Statistik und Downloads
  ([ADR 0024](docs/adr/0024-taegliche-aenderungen.md)).
- **Überwachung** mit `make health` und `make monitor`, auf Wunsch mit Meldung nach außen
  ([ADR 0026](docs/adr/0026-monitoring.md)). `make metrics` zeigt den Verlauf mit Prometheus und Grafana
  ([ADR 0029](docs/adr/0029-diagramme.md)).
- **Verlauf der Erfassung** seit 2021 auf der Seite jeder Region. Die Vergangenheit liest `make history` einmalig aus
  einer OSM-Historie, ein neuer Import ist nicht nötig ([ADR 0027](docs/adr/0027-verlauf.md)).
- **Schutz vor Missbrauch:** Limits je Besucher und für alle zusammen, Sperren für Bots. Der Reverse Proxy muss dafür
  `X-Real-IP` weitergeben ([Vorlagen](proxy/README.md), [ADR 0030](docs/adr/0030-missbrauch.md)).
- **Fehler in OSM-Daten** in `api.tag_issue`, etwa widersprüchliche Tags oder zu schmale Fahrgassen.
- **Quelle, Lizenz und Datenstand** in allen exportierten Dateien, dazu ein [Methodikbericht](docs/methodik.md).

### Geändert
- Kacheldienst und API werden selbst gebaut, ohne die bekannten Lücken der fertigen Images. Adressen und Antworten
  bleiben gleich ([ADR 0031](docs/adr/0031-dienste-selbst-bauen.md)).
- PostgreSQL 19 und PostGIS 3.7 statt 17 und 3.5, die Ergebnisse bleiben gleich.
- Das Schema `legacy` heißt wieder `processing` und enthält alle Layer des alten Kartenservers
  ([Unterschiede](docs/migration.md#alte-schnittstelle)).
- Die Karte liegt unter `/karte.html`, alte Links leiten dorthin weiter.
- Gleiche Parkstreifen werden über mehrere Ways gemeinsam gezählt, in Berlin 0,6 % mehr Stellplätze
  ([ADR 0013](docs/adr/0013-verbundene-streifen.md)).
- Der Bordstein richtet sich nach der Mitte der freien Fahrgasse ([ADR 0008](docs/adr/0008-fahrgasse.md)).

### Behoben
- Der Kacheldienst stürzt nicht mehr ab, wenn gleichzeitig Kacheln und Ebenenlisten abgerufen werden.
- Fußgängerzonen ohne Parktags gelten nicht mehr als Datenlücke ([ADR 0018](docs/adr/0018-fussgaengerzonen.md)).
- Straßenseiten mit `access=no`, die für Pkw, Behinderte oder Carsharing freigegeben sind, galten als Parkverbot. In
  Berlin kommen dadurch 12 km Parkstreifen hinzu.
