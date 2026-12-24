# Changelog

Was sich für Nutzer der Daten und der Befehle ändert, Neuestes zuerst. Aufbau nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/). Warum etwas so entschieden wurde, steht in den
[ADRs](docs/adr/README.md), Unterschiede zur alten Pipeline in der [Migration](docs/migration.md).

## Unveröffentlicht

Noch gibt es keine veröffentlichte Version. Die erste wird 0.1.0.

**Beim Aktualisieren:** Die OSM-Datei muss neu importiert werden (`make import`), danach `make process`.
Regionen bleiben erhalten.

### Hinzugefügt
- Parkstreifen, Kapazität und Stellplätze entlang der Straße, mit freigehaltenen Kreuzungen, Zufahrten,
  Querungen und Ampeln.
- Separat erfasste Parkflächen an der Straße ([ADR 0009](docs/adr/0009-parkflaechen.md)).
- Regionen, die jederzeit dazukommen können, und laufende Aktualisierung aus OSM mit `make update` und
  `make follow` ([ADR 0010](docs/adr/0010-regionen.md)).
- Haltestellen sperren den Parkstreifen auf ihrer Straßenseite
  ([ADR 0011](docs/adr/0011-haltestellen.md)).
- Hindernisse wie Bäume, Fahrradständer und Laderampen unterbrechen den Parkstreifen. In Berlin entfallen
  dadurch 1,2 % der Stellplätze ([ADR 0012](docs/adr/0012-hindernisse.md)).
- Parkregeln als Klassen in `api.segment`: `management` (kostenfrei, Parkschein, Bewohner, gemischt,
  unbekannt), `restrictions`, `restrictions_temporary` und `access_type`. Dazu die Tags
  `access_conditional` und `maxstay_conditional`. `processing.parking_segments` enthält wieder
  `condition_class` und `parking_access_type` ([ADR 0014](docs/adr/0014-parkregeln.md)).
- Parkplätze, Garagen, Parkhäuser und einzelne Stellplätze abseits der Straße in `api.parking_lot`, Einfahrten
  in `api.parking_entrance`, beide auch im Export. In Berlin sind das 534.118 Stellplätze, davon 85 %
  geschätzt. Die Zahlen an der Straße bleiben davon getrennt ([ADR 0015](docs/adr/0015-parkplaetze.md)).
- Einzelne Stellplätze an der Straße, die als Punkt oder als `amenity=parking_space` erfasst sind, ersetzen dort
  den Parkstreifen. Behindertenplätze sind dabei 7,0 m lang, quer 3,5 m breit. Punkte stehen in der neuen
  Spalte `node_id` von `api.segment` ([ADR 0016](docs/adr/0016-einzelne-stellplaetze.md)).
- Statistik je Region und Verwaltungsgebiet in `api.statistics`: Stellplätze nach Bewirtschaftung, Länge der
  Straßenseiten und wie vollständig sie erfasst sind. `make statistics` zeigt sie, `make export` schreibt sie
  zusätzlich als Excel- und CSV-Tabelle ([ADR 0020](docs/adr/0020-statistik.md)).
- `make serve` startet einen Webserver mit Karte, Vektorkacheln, API und Downloads. Die Karte zählt Stellplätze im
  Ausschnitt oder je Gebiet, filtert sie und zeigt den passenden API-Aufruf. Sie zeigt auch, wo laut OSM nicht
  geparkt wird, lässt sich drehen und wieder einnorden, zeigt den eigenen Standort und führt zum Bearbeiten nach
  OpenStreetMap. Eine Übersicht zeigt alle Regionen, je Region gibt es eine Statistik mit Bezirken und
  Stadtteilen. Die alten Adressen von vts.mapwebbing.eu funktionieren dort weiter ([ADR 0021](docs/adr/0021-webserver.md)).
- `api.cutout` enthält die Flächen, die aus den Parkstreifen ausgestanzt werden, mit ihrem Grund. Die Karte zeigt
  sie als eigene Ebene, nach Grund eingefärbt.
- `api.statistics` teilt die Stellplätze auch nach Lage (`capacity_position_*`) und Ausrichtung
  (`capacity_orientation_*`) auf, die Karte zeigt beides je Gebiet.
- Straßensuche: `api.street` verzeichnet alle Straßen je Gebiet, `api.search_street` findet sie auch bei anderer
  Schreibweise und mit Ort. Die Karte sucht damit nach Straßen. Ihre Adresse enthält jetzt auch Auswahl, Filter
  und Ebenen und lässt sich so weitergeben. Beim nächsten `process` wird einmalig alles neu berechnet, ein neuer
  Import ist nicht nötig.
- `make downloads` schreibt alle Regionen für den Webserver, `make follow` erledigt das einmal am Tag.
- `api.parking_area` enthält separat erfasste Parkflächen an der Straße in ihrer Form aus OSM, `api.segment` die
  neue Spalte `lane_width_m`.
- `parking_space=disabled` und `parking_space=charging` zählen als Einschränkung.
- Versetztes Parken in schmalen Straßen (`parking:both:staggered=yes`) zählt je Seite zur Hälfte, erkennbar an
  der neuen Spalte `is_staggered` in `api.segment`. In Berlin entfallen dadurch 2,9 % der Stellplätze
  ([ADR 0017](docs/adr/0017-versetztes-parken.md)).
- `api.tag_issue` meldet schmale Straßen, in denen beidseitiges Parken zu wenig Fahrgasse frei lässt
  (`lane_too_narrow`).
- `api.tag_issue` meldet Carsharing-Stationen am Parkstreifen, zu denen kein Carsharing-Platz erfasst ist
  (`car_sharing_without_space`, [ADR 0019](docs/adr/0019-carsharing.md)).
- `api.tag_issue` meldet Haltestellen, deren Straßenseite unklar ist (`stop_without_side`).

### Geändert
- Berechnung und Downloads sind schneller. `make downloads ARGS="--jobs 2"` schreibt mehrere Regionen
  gleichzeitig, `make follow` nutzt dafür `FOLLOW_JOBS`. Der nächste Aufruf von `make process` berechnet einmalig
  alles neu, die Ergebnisse ändern sich dadurch nicht. Ein neuer Import ist dafür nicht nötig.
- Das Schema `legacy` heißt wieder `processing` wie in der alten Pipeline und enthält jetzt alle Layer des alten
  Kartenservers ([Unterschiede](docs/migration.md#alte-schnittstelle)).
- Gleiche Parkstreifen werden über mehrere Ways gemeinsam gezählt, in Berlin 0,6 % mehr Stellplätze.
  `capacity` eines Segments kann dadurch um etwa eins von seiner Länge abweichen, und an Way-Grenzen gibt es
  sehr kurze Segmente ([ADR 0013](docs/adr/0013-verbundene-streifen.md)).
- Der Bordstein richtet sich nach der Mitte der freien Fahrgasse
  ([ADR 0008](docs/adr/0008-fahrgasse.md)).
- `process`, `update`, `region add` und `region remove` brechen ab, wenn der Bestand mit älteren Regeln
  eingelesen wurde, statt falsch zu rechnen.

### Behoben
- Fußgängerzonen ohne Parktags gelten nicht mehr als Datenlücke. `status` in `api.kerb_line` ist dort
  `not_expected`, und die Erfassungsquote lässt sie aus. Ohne Breitenangabe sind sie 5 m statt 11 m breit
  ([ADR 0018](docs/adr/0018-fussgaengerzonen.md)).
- Straßenseiten mit `access=no`, die für Pkw, Behinderte oder Carsharing freigegeben sind, galten als
  Parkverbot. In Berlin kommen dadurch 12 km Parkstreifen hinzu.
- Widerspricht eine Seite `parking:both`, wird das je Tag nur noch einmal gemeldet.
- Parkflächen über mehrere Ways waren zu lang, wenn der Bordstein am Übergang springt.
- Gegenüber von Einmündungen fehlte ein kleines Stück Parkstreifen, wenn dort der Way wechselt.
