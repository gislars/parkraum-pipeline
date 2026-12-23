# Migration von osm-parking-processing

## Stand

| Funktion | Stand |
|---|---|
| Parken am Fahrbahnrand, Kapazität, Stellplätze | übernommen |
| Kreuzungen, Zufahrten, Querungen, Ampeln | übernommen, neu umgesetzt |
| Vergleich mit der alten Pipeline je Straßenseite | erledigt, siehe unten |
| Parkflächen an der Straße (`parking=separate`) | übernommen, neu umgesetzt |
| Parkplätze, Garagen, Stellplätze als Punkt | offen |
| Haltestellen (Bus, Tram) | offen |
| Hindernisse, Rampen, Fahrradständer, Gehwegübergänge, Sperrflächen | offen |
| Zusammenführen gleicher Streifen über mehrere Ways (#66) | offen |
| `condition_class` und `parking_access_type` (#80, #86) | offen |
| Statistik je Verwaltungsgebiet | offen |
| Regionen und laufende OSM-Aktualisierung | übernommen, neu umgesetzt ([ADR 0010](adr/0010-regionen.md)) |
| Kartendienst (pg_tileserv, Cache) | offen |

## Bewusste Unterschiede

| Alt | Neu | Grund |
|---|---|---|
| Kapazität gerundet, unterschiedlich je Tabelle | nur ganze Fahrzeuge, überall gleich | [ADR 0006](adr/0006-kapazitaet.md) |
| Schnittpunkte der Bordsteinlinien ausgestanzt | Fläche der kreuzenden Straße ausgestanzt | [ADR 0007](adr/0007-kreuzungen.md) |
| `parking:both` und `parking:left` zusammen: Seite verworfen | Seite gilt, Widerspruch wird gemeldet | weniger Datenverlust |
| `restriction=no_parking/no_stopping` nur als Attribut | gilt als Parkverbot | entspricht der Bedeutung des Tags |
| veraltetes `parking:condition:*` | wird nicht gelesen | in OSM abgelöst |
| Baustellen wie normale Straßen | kein Parken, aber Einmündungen bleiben frei (#9) | in der Baustelle ist Parken nicht möglich |
| Einbahnstraßen und einseitiges Parken mit eigener Offset-Regel | eine Regel für alle | [ADR 0008](adr/0008-fahrgasse.md) |
| Kreuzungsabstand auch bei Parkflächen, Kapazität aus der Fläche | nur Zufahrten und Querungen, Kapazität aus der Länge | [ADR 0009](adr/0009-parkflaechen.md) |
| Parkfläche mit eigener ID als `osm_id` | `way_id` der Straße, Fläche in `area_id` | einheitlich |
| Extrakt je Region, danach alles neu importieren und rechnen | ein Bestand, gerechnet wird nur Geändertes | [ADR 0010](adr/0010-regionen.md) |
| IDs bei jedem Lauf neu | IDs aus OSM-ID, Seite und Abschnitt | [Datenmodell](datenmodell.md#ids) |
| überall EPSG:25833 | UTM-Zone der Kachel | Längen stimmen auch im Westen |
| Service-Wege verlieren Kapazität und Regeln | werden wie Straßen behandelt | Fehler der alten Pipeline |

## Übergangs-Views

`legacy.parking_segments`, `parking_spaces` und `parking_lanes` behalten die alten Spaltennamen.
Es fehlen: `highway_width_proc_effective`, `width`, `error_output`, `condition_class`,
`parking_access_type`. `parking_segments` enthält nur Parkstreifen; Verbote stehen in
`parking_lanes`. Wer das Schema fest einträgt, muss `processing` durch `legacy` ersetzen.

## Vergleich mit der alten Pipeline

Nord-Neukölln, OSM-Stand August 2024, dieselbe Datei für beide. Alt ist `local_dev` mit den offenen
Änderungen vom Dezember 2026. Korrigiert wurde nur ein Fehler darin, durch den die Breite der
Parkstreifen auf der Fahrbahn immer 0 war.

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
