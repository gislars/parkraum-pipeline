# Migration von osm-parking-processing

## Stand

| Funktion | Stand |
|---|---|
| Parken am Fahrbahnrand, Kapazität, Stellplätze | übernommen |
| Kreuzungen, Zufahrten, Querungen, Ampeln | übernommen, neu umgesetzt |
| Wendekreise und Wendeschleifen (#5), 8 m vor Kreuzungen mit Radweg | neu ([ADR 0028](adr/0028-radwege-und-wendeplaetze.md)) |
| Vergleich mit der alten Pipeline je Straßenseite | erledigt, siehe unten |
| Parkflächen an der Straße (`parking=separate`) | übernommen, neu umgesetzt |
| Parkplätze, Garagen, einzelne Stellplätze (#11, #71, #72) | übernommen, neu umgesetzt ([ADR 0015](adr/0015-parkplaetze.md)) |
| Einzeln erfasste Stellplätze direkt an der Straße (#2) | neu ([ADR 0016](adr/0016-einzelne-stellplaetze.md)) |
| Versetztes Parken in schmalen Straßen (#21) | neu ([ADR 0017](adr/0017-versetztes-parken.md)) |
| Fußgängerzonen ohne Parktags (#101) | neu ([ADR 0018](adr/0018-fussgaengerzonen.md)) |
| Ladesäulen neben dem Parkstreifen | neu, Plätze gelten als zum Laden reserviert ([ADR 0022](adr/0022-ladesaeulen.md)) |
| Carsharing (#98) | Plätze übernommen, Meldung für Stationen neu ([ADR 0019](adr/0019-carsharing.md)) |
| Haltestellen (Bus, Tram) | übernommen, neu umgesetzt ([ADR 0011](adr/0011-haltestellen.md)) |
| Hindernisse, Rampen, Fahrradständer, Sperrflächen | übernommen, neu umgesetzt ([ADR 0012](adr/0012-hindernisse.md)) |
| Gehwegübergänge (`footway=crossing` ohne Querungsknoten) | offen |
| Zusammenführen gleicher Streifen über mehrere Ways (#66) | übernommen, neu umgesetzt ([ADR 0013](adr/0013-verbundene-streifen.md)) |
| `condition_class` und `parking_access_type` (#80, #86) | übernommen, neu umgesetzt ([ADR 0014](adr/0014-parkregeln.md)) |
| Statistik je Verwaltungsgebiet | übernommen, neu umgesetzt ([ADR 0020](adr/0020-statistik.md)) |
| Regionen und laufende OSM-Aktualisierung | übernommen, neu umgesetzt ([ADR 0010](adr/0010-regionen.md)) |
| Kartendienst, Downloads und alte Adressen | übernommen, neu umgesetzt ([ADR 0021](adr/0021-webserver.md)) |

## Bewusste Unterschiede

| Alt | Neu | Grund |
|---|---|---|
| Kapazität gerundet, unterschiedlich je Tabelle | nur ganze Fahrzeuge, überall gleich | [ADR 0006](adr/0006-kapazitaet.md) |
| jede erfasste Kapazität zählt | über 500 am Straßenrand ein Tippfehler, geschätzt und gemeldet | [ADR 0006](adr/0006-kapazitaet.md) |
| Schrägparken mit 45° gerechnet | 54° wie im Methodenbericht, dazu passt der Abstand von 3,1 m | [parameters.toml](../src/parkraum/parameters.toml) |
| Wohnstraßen ohne `width` 11 m breit | 8 m | näher am kartierten Bordstein, wie [street_parking.py](https://github.com/SupaplexOSM/street_parking.py) seit Juni 2026 |
| `primary`, `secondary`, `tertiary` ohne `width` 17, 15 und 13 m breit | 11 m | näher am kartierten Bordstein |
| Schnittpunkte der Bordsteinlinien ausgestanzt | Fläche der kreuzenden Straße ausgestanzt | [ADR 0007](adr/0007-kreuzungen.md) |
| `parking:both` und `parking:left` zusammen: Seite verworfen | Seite gilt, Widerspruch wird gemeldet | weniger Datenverlust |
| `restriction=no_parking/no_stopping` nur als Attribut | gilt als Parkverbot | entspricht der Bedeutung des Tags |
| veraltetes `parking:condition:*` | wird nicht gelesen | in OSM abgelöst |
| Baustellen wie normale Straßen | kein Parken, aber Einmündungen bleiben frei (#9) | in der Baustelle ist Parken nicht möglich |
| Einbahnstraßen und einseitiges Parken mit eigener Offset-Regel | eine Regel für alle | [ADR 0008](adr/0008-fahrgasse.md) |
| Parkflächen auf der Fahrbahn ohne Einfluss auf den Bordstein | belegen Breite wie ein Parkstreifen | [ADR 0008](adr/0008-fahrgasse.md) |
| Bordstein folgt der OSM-Linie auch an der Teilung in Richtungsfahrbahnen | läuft außen gerade weiter | [ADR 0032](adr/0032-richtungsfahrbahnen.md) |
| Streifen gerader Parkflächen folgt jedem Knick der OSM-Linie | behält die Richtung der Fläche | [ADR 0033](adr/0033-richtung-der-parkflaechen.md) |
| Kreuzungsabstand auch bei Parkflächen, Kapazität aus der Fläche | nur Zufahrten und Querungen, Kapazität aus der Länge | [ADR 0009](adr/0009-parkflaechen.md) |
| Haltestelle auf der Straßenlinie sperrt beide Seiten | nur die Seite des Bahnsteigs | [ADR 0011](adr/0011-haltestellen.md) |
| Mobilitätsstationen auf der Fahrbahn zählen nicht als Hindernis | sperren ihre ganze Länge | [ADR 0012](adr/0012-hindernisse.md) |
| Fahrradständer als Punkt: 2 m Lücke, mit `obstacle:parking` 1,6 m je Bügel als Radius | immer 1,6 m je Bügel als Breite | [ADR 0012](adr/0012-hindernisse.md) |
| Gleiche Streifen je Straßenname zu einer Linie verschmolzen | ein Segment je Way, Fahrzeuge gemeinsam gezählt | [ADR 0013](adr/0013-verbundene-streifen.md) |
| `condition_class` ohne `free`, wenn `access` fehlt | `free` bei jedem `fee=no` ohne Parkzone | Vergleich mit einem leeren Wert, Fehler der alten Pipeline |
| `condition_class` ohne zeitweise Regeln | mit, in `api` als eigene Spalte | [ADR 0014](adr/0014-parkregeln.md) |
| `access=private` gilt als Bewohnerparken | `private`, Bewohner nur mit `private=residents` | [ADR 0014](adr/0014-parkregeln.md) |
| Parkplätze in `parking_poly`, 12,2 m² je Stellplatz für alle Arten | `api.parking_lot`, Fläche je Stellplatz nach Art, Größe und Etagen | [ADR 0015](adr/0015-parkplaetze.md) |
| `parking:both:staggered` nicht beachtet, beide Seiten zählen voll | jede Seite zählt halb | [ADR 0017](adr/0017-versetztes-parken.md) |
| Fußgängerzonen ohne Parktags als `data_missing` | eigener Status `not_expected` | [ADR 0018](adr/0018-fussgaengerzonen.md) |
| Parkfläche mit eigener ID als `osm_id` | `way_id` der Straße, Fläche in `area_id` | einheitlich |
| Extrakt je Region, danach alles neu importieren und rechnen | ein Bestand, gerechnet wird nur Geändertes | [ADR 0010](adr/0010-regionen.md) |
| IDs bei jedem Lauf neu | IDs aus OSM-ID, Seite und Abschnitt | [Datenmodell](datenmodell.md#ids) |
| überall EPSG:25833 | UTM-Zone der Kachel | Längen stimmen auch im Westen |
| Service-Wege verlieren Kapazität und Regeln | werden wie Straßen behandelt | Fehler der alten Pipeline |

## Issues des Ursprungsprojekts

Nummern aus [osm-parking-processing](https://github.com/osmberlin/osm-parking-processing/issues), dort wird
nichts geändert. „Umgesetzt“ heißt: Die Regel gibt es. „Geprüft“ heißt: Die gemeldeten Orte stimmen auch
mit Berliner Daten vom Dezember 2026.

| Stand | Issues |
|---|---|
| Umgesetzt | #2, #9, #21, #30, #48, #61, #64, #66, #70, #71, #72, #77, #80, #85, #86, #87, #89, #91, #92, #97, #98, #100, #101, #106 |
| Geprüft | #43, #59, #62, #93 (dort gilt kein Parken; der berechnete Bordstein liegt 1 bis 2 m neben dem kartierten) |
| Geprüft, Rest offen | #4 (Kreuzung stimmt, Parken in scharfen Kurven ohne Kreuzung ungeklärt), #32 (alle Flächen vorhanden; an 124 Flächen in Berlin, meist an Straßenecken, läuft der Streifen etwas um die Ecke) |
| Umgesetzt, Ort bei Hannover nicht geprüft | #69 |
| Teilweise | #5 (Bahnübergänge offen), #11 (falsch als `parking=surface` erfasste Flächen zählen als Parkplatz), #40 (nur als Fläche) |
| Offen: Statistik, Export und Karte | #28, #35, #41, #44, #50, #76, #81 |
| Außerhalb der Berechnung | #14, #19, #105 |

## Alte Schnittstelle

Das Schema `processing` und die Adressen `/processing.*`, `/index.json` und `/export/` verhalten sich wie auf
vts.mapwebbing.eu. Die Projektseite und der Atlas (TILDA) brauchen nur eine neue Serveradresse, oder keine Änderung,
wenn die Domain auf den neuen Server zeigt ([ADR 0021](adr/0021-webserver.md)).

Verglichen im Dezember 2026 mit denselben Abrufen wie der Atlas: Alle Layer sind da, und alle Felder, die er
für Farben und Filter liest, haben denselben Typ. Abweichungen:

| Feld oder Layer | Neu |
|---|---|
| `id` in allen Layern außer `boundaries_stats` | größere Zahl, bleibt dafür zwischen Läufen gleich |
| `boundaries_stats.id` | OSM-Relation statt laufender Nummer |
| `width` in `parking_segments` | immer leer |
| `surface` und `private` in `parking_poly` | leer beziehungsweise nicht vorhanden |
| `capacity_status` | `other` kommt nicht mehr vor |
| Fahrradständer | nicht mehr in `parking_poly` |
| `boundaries_stats`: Längen | Straßenlänge je Lage des Parkens. Straßen mit separater Parkfläche zählen als `street_side_km` |
| `done_percent` | Anteil der erfassten Straßenseiten, `coverage_percent` in `api.statistics` |
| `buffer_highways` | leer, die Kreuzungen stehen in `buffer_kerb_intersections` |
| Übrige `buffer_*` | nur Sperrungen, die einen Parkstreifen treffen |
| `error_output` | entfällt |

`condition_class` ist leer, wenn die Gebühr nicht erfasst ist und keine Einschränkung gilt.

**Vor dem Umschalten** müssen alle Regionen der Projektseite angelegt und berechnet sein. Dafür braucht es einen
Import von ganz Deutschland; geprüft ist bisher nur Berlin.

## Vergleich mit der alten Pipeline

Nord-Neukölln, OSM-Stand August 2024, dieselbe Datei für beide. Alt ist `local_dev` mit den offenen
Änderungen vom Dezember 2026. Korrigiert wurde nur ein Fehler darin, durch den die Breite der
Parkstreifen auf der Fahrbahn immer 0 war. Die neuen Werte stammen aus der Zeit vor den
Regeln für Haltestellen und Hindernisse, die in diesem Ausschnitt 160 und 486 Stellplätze kosten, und vor dem
gemeinsamen Zählen über mehrere Ways, das 163 hinzufügt.

| Parken an der Straßenlinie | Alt | Neu |
|---|---|---|
| Länge | 108,6 km | 108,7 km |
| Stellplätze, abgerundet | 21.700 | 21.769 |

| Separat erfasste Parkflächen | Alt | Neu |
|---|---|---|
| Flächen in beiden (614): Länge | 11,6 km | 12,8 km |
| Flächen in beiden: Stellplätze | 3.382 | 3.784 |
| davon mit erfasster Kapazität, laut OSM 1.547 | 1.352 | 1.547 |
| nur in einer Pipeline vorhanden | 0 | 129 Flächen, 4,4 km |

Ohne Parkflächen wich die Länge je Straßenseite im Median nicht ab, je Parkfläche um 0,5 m. Neu ist sie
länger, weil der Kreuzungsabstand entfällt. Neu nicht enthalten ist das Parken auf vier Baustellen
(0,5 km).

Bei 13 Straßenseiten, zum Beispiel der Ilsestraße, war der alte Parkstreifen länger als die Straße
selbst, zusammen gut 1 km. Dort berührten mindestens zwei Flächen die Straße, und Linien lagen doppelt.
Das ist jetzt durch einen Test ausgeschlossen.
