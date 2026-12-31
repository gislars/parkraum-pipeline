# Migration von osm-parking-processing

Für alle, die Karten, Daten oder Downloads der alten Pipeline
[osm-parking-processing](https://github.com/osmberlin/osm-parking-processing) nutzen und auf diese umsteigen. Alle
Funktionen sind übernommen.

## Umsteigen

1. Prüfen, ob alle benötigten Regionen angelegt und berechnet sind: `make region ARGS="list"`. Fehlende wie im
   [README](../README.md) beschrieben anlegen.
2. In der Anwendung die Serveradresse ändern oder die Domain auf den neuen Server zeigen lassen. Layer, Felder und
   Pfade heißen wie bisher, die wenigen Abweichungen stehen unter [Alte Schnittstelle](#alte-schnittstelle).
3. Mit anderen Zahlen rechnen: Viele Regeln sind genauer geworden, siehe [Andere Ergebnisse](#andere-ergebnisse).
4. Später auf `api` wechseln. Dort gibt es mehr Angaben, siehe [Neue Schnittstelle](#neue-schnittstelle).

## Alte Schnittstelle

Das Schema `processing` und die Adressen `/processing.*`, `/index.json` und `/export/` bleiben bestehen, bis
Projektseite und Atlas (TILDA) umgestellt sind ([ADR 0021](adr/0021-webserver.md)). Abweichungen:

| Feld oder Layer | Neu |
|---|---|
| `id` in allen Layern außer `boundaries_stats` | größere Zahl, bleibt dafür zwischen Läufen gleich |
| `osm_id` in `parking_segments` bei Parkflächen | Way der Straße; die Fläche selbst steht nur in `api.segment` als `area_id` |
| `width` in `parking_segments` | immer leer |
| `capacity_status` | `other` kommt nicht mehr vor |
| `condition_class` | nennt auch zeitweise Regeln; leer, wenn die Gebühr nicht erfasst ist und keine Einschränkung gilt |
| `parking_poly` | `surface` ist leer, `private` entfällt, Fahrradständer sind nicht mehr enthalten |
| `boundaries_stats.id` | OSM-Relation statt laufender Nummer |
| `boundaries_stats`: Längen | Straßenlänge je Lage des Parkens. Straßen mit separater Parkfläche zählen als `street_side_km` |
| `boundaries_stats.done_percent` | Anteil der erfassten Straßenseiten |
| `buffer_highways` | leer, die Kreuzungen stehen in `buffer_kerb_intersections` |
| übrige `buffer_*` | nur Sperrungen, die einen Parkstreifen treffen |
| `error_output` | entfällt; Hinweise zu OSM-Daten stehen in `api.tag_issue` |

## Neue Schnittstelle

Neue Anwendungen lesen das Schema `api`. Alle Spalten beschreibt das [Datenmodell](datenmodell.md).

| Alt | Neu |
|---|---|
| `parking_segments`, `parking_segments_label` | `api.segment`; Seiten ohne Parken in `api.kerb_line` |
| `parking_spaces` | `api.space` |
| `parking_lanes` | `api.kerb_line` |
| `parking_poly` | `api.parking_area` an der Straße, `api.parking_lot` abseits davon |
| `boundaries_stats` | `api.statistics` |
| `buffer_*` | `api.cutout`, der Grund steht in `reason` |

## Andere Ergebnisse

### Kapazität

| Alt | Neu |
|---|---|
| je Tabelle anders gerundet | in allen Tabellen gleich: an Straßenlinien abgerundet ([ADR 0006](adr/0006-kapazitaet.md)), auf Parkflächen gerundet |
| jede erfasste Kapazität zählt | über 500 am Straßenrand gilt als Tippfehler und wird geschätzt ([ADR 0006](adr/0006-kapazitaet.md)) |
| `est_capacity` wird nicht gelesen | zählt, wenn `capacity` fehlt ([ADR 0015](adr/0015-parkplaetze.md), [ADR 0040](adr/0040-stellplaetze-der-parkflaechen.md)) |
| Schrägparken mit 45° | mit 54° |
| Parkflächen an der Straße: aus der Fläche geschätzt, mit Abstand zur Kreuzung | aus Fläche, Tiefe und Winkel berechnet; der Abstand gilt als eingezeichnet ([ADR 0009](adr/0009-parkflaechen.md), [ADR 0040](adr/0040-stellplaetze-der-parkflaechen.md)) |
| Schrägparkflächen wie alle anderen aus der Fläche geschätzt | der Streifen folgt der Kante an der Straße ([ADR 0035](adr/0035-schraege-parkflaechen.md)), die Anzahl dem Winkel des Umrisses |
| manche Parkflächen an Straßen und Zufahrten fehlten | alle zählen, außer privaten ([ADR 0009](adr/0009-parkflaechen.md)) |
| Parkplätze: 12,2 m² je Stellplatz | je nach Art, Größe und Etagen ([ADR 0015](adr/0015-parkplaetze.md)) |
| versetztes Parken (`parking:both:staggered`) zählt auf beiden Seiten voll | jede Seite zählt halb ([ADR 0017](adr/0017-versetztes-parken.md)) |
| Zufahrts- und Betriebswege verlieren Kapazität und Parkregeln | zählen mit, wenn dort Parken erfasst ist |
| gleiche Streifen einer Straße zu einer Linie verschmolzen | ein Segment je Way, Fahrzeuge gemeinsam gezählt ([ADR 0013](adr/0013-verbundene-streifen.md)) |

### Freizuhaltende Stellen

| Alt | Neu |
|---|---|
| Kreuzung: Umkreis um die Schnittpunkte der Bordsteine | Fläche der kreuzenden Straße mit Abstand ([ADR 0007](adr/0007-kreuzungen.md)) |
| überall 5 m vor Kreuzungen | 8 m, wenn rechts ein Radweg angelegt ist ([ADR 0028](adr/0028-radwege-und-wendeplaetze.md)) |
| Wendekreise und Wendeschleifen nicht beachtet | bleiben frei ([ADR 0028](adr/0028-radwege-und-wendeplaetze.md)) |
| nur `highway=service` gilt als Zufahrt | auch Feldwege, Feuerwehrzufahrten und Gehwege mit Freigabe für Kfz |
| Haltestelle auf der Straßenlinie sperrt beide Seiten | nur die Seite des Bahnsteigs ([ADR 0011](adr/0011-haltestellen.md)) |
| Mobilitätsstationen auf der Fahrbahn zählen nicht | sperren ihre ganze Länge ([ADR 0012](adr/0012-hindernisse.md)) |
| Fahrradständer als Punkt: 2 m Lücke, mit `obstacle:parking` 1,6 m je Bügel als Radius | immer 1,6 m je Bügel als Breite ([ADR 0012](adr/0012-hindernisse.md)) |

### Parkregeln und Status

| Alt | Neu |
|---|---|
| `restriction=no_parking/no_stopping` nur als Attribut | gilt als Parkverbot |
| `parking:both` und `parking:left` zusammen: Seite verworfen | die einzelne Seite gilt, der Widerspruch wird gemeldet |
| `fee=no` ohne `access`: nicht als `free` erkannt | `free`, wenn keine Parkzone erfasst ist |
| `access=private` gilt als Bewohnerparken | `private`, Bewohner nur mit `private=residents` ([ADR 0014](adr/0014-parkregeln.md)) |
| `parking:condition:*` | wird nicht gelesen, in OSM abgelöst |
| Baustellen wie normale Straßen | dort kein Parken, Einmündungen bleiben frei |
| Fußgängerzonen ohne Parktags gelten als nicht erfasst | in `api` eigener Status `not_expected` ([ADR 0018](adr/0018-fussgaengerzonen.md)) |
| Ladesäulen nicht beachtet | Plätze daneben gelten als zum Laden reserviert ([ADR 0022](adr/0022-ladesaeulen.md)) |

### Lage der Parkstreifen

| Alt | Neu |
|---|---|
| ohne `width`: Wohnstraßen 11 m, `primary` 17, `secondary` 15, `tertiary` 13 m breit | Wohnstraßen 8 m, die übrigen 11 m |
| Parkflächen auf der Fahrbahn ohne Einfluss auf den Bordstein | belegen Breite wie ein Parkstreifen ([ADR 0008](adr/0008-fahrgasse.md)) |
| Einbahnstraßen und einseitiges Parken mit eigener Regel | eine Regel für alle ([ADR 0008](adr/0008-fahrgasse.md)) |
| Bordstein knickt an der Teilung in Richtungsfahrbahnen mit der OSM-Linie | läuft außen gerade weiter ([ADR 0032](adr/0032-richtungsfahrbahnen.md)) |
| Streifen an Parkflächen folgt jedem Knick der OSM-Linie | behält die Richtung der Fläche ([ADR 0033](adr/0033-richtung-der-parkflaechen.md)) |
| Parkflächen quer zur Straße oder über deren Ende hinaus: aus der Fläche geschätzt | aus ihrer eigenen Länge berechnet ([ADR 0036](adr/0036-laenge-der-parkflaechen.md)) |
| Form der Parkflächen ohne Einfluss auf die Stellen zum Parken | Einschnitte und spitze Enden werden abgezogen, unter 1,4 m Tiefe gibt es keinen Stellplatz ([ADR 0038](adr/0038-form-der-parkflaechen.md)) |

## Offene Wünsche aus dem alten Projekt

Im alten Projekt wurden nicht alle Issues gelöst, die Nummern verweisen auf
die [Issues](https://github.com/osmberlin/osm-parking-processing/issues) dort. Diese Issues sind weiter offen.

| Issue | Was fehlt |
|---|---|
| #4 | Parken in scharfen Kurven ohne Kreuzung |
| #5 | abgesenkte Bordsteine, Bahnübergänge, Haltestellen mit `opening_hours` |
| #11 | falsch als `parking=surface` erfasste Flächen an der Straße zählen als Parkplatz |
| #40 | Schutzzonen und Sperrflächen, die nicht als Fläche erfasst sind |
| #44 | Hinweise auf fehlende Lage und fehlende Parkregeln |
| #50 | CSV je Straße; je Gebiet gibt es sie |
| #81 | Filter der Karte nach Parkzone und zeitweisen Verboten |
| – | Gehwegübergänge (`footway=crossing`) ohne Querungsknoten bleiben nicht frei |

In dieser Pipeline umgesetzt sind #2, #9, #14, #21, #28, #30, #32, #35, #41, #43, #48, #59, #61, #62, #64, #66, #69,
#70, #71, #72, #76, #77, #80, #85, #86, #87, #89, #91, #92, #93, #97, #98, #100, #101 und #106. Bei #32 bleibt eine
Ungenauigkeit: An manchen Straßenecken läuft der Streifen einer Parkfläche etwas um die Ecke. 