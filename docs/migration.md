# Migration von osm-parking-processing

## Stand

| Funktion | Stand |
|---|---|
| Parken am Fahrbahnrand, Kapazität, Stellplätze | übernommen |
| Kreuzungen, Zufahrten, Querungen, Ampeln | übernommen, neu umgesetzt |
| Referenz aus der alten Pipeline einfrieren und je Straße vergleichen | **als Nächstes** |
| Separat erfasste Parkflächen (`parking=separate`, `amenity=parking`) | offen |
| Haltestellen (Bus, Tram) | offen |
| Hindernisse, Rampen, Fahrradständer, Gehwegübergänge, Sperrflächen | offen |
| Zusammenführen gleicher Streifen über mehrere Ways (#66) | offen |
| `condition_class` und `parking_access_type` (#80, #86) | offen |
| Statistik je Verwaltungsgebiet, Regionen | offen |
| Laufende OSM-Aktualisierung (Replikation) | offen |
| Kartendienst (pg_tileserv, Cache) | offen |

## Bewusste Unterschiede

| Alt | Neu | Grund |
|---|---|---|
| Kapazität gerundet, unterschiedlich je Tabelle | nur ganze Fahrzeuge, überall gleich | [ADR 0006](adr/0006-kapazitaet.md) |
| Schnittpunkte der Bordsteinlinien ausgestanzt | Fläche der kreuzenden Straße ausgestanzt | [ADR 0007](adr/0007-kreuzungen.md) |
| `parking:both` und `parking:left` zusammen: Seite verworfen | Seite gilt, Widerspruch wird gemeldet | weniger Datenverlust |
| `restriction=no_parking/no_stopping` nur als Attribut | gilt als Parkverbot | entspricht der Bedeutung des Tags |
| veraltetes `parking:condition:*` | wird nicht gelesen | in OSM abgelöst |
| `highway=construction` | wird nicht verarbeitet (#9) | dort ist kein Parken möglich |
| Service-Wege verlieren Kapazität und Regeln | werden wie Straßen behandelt | Fehler der alten Pipeline |

## Übergangs-Views

`legacy.parking_segments`, `parking_spaces` und `parking_lanes` behalten die alten Spaltennamen.
Es fehlen: `highway_width_proc_effective`, `width`, `error_output`, `condition_class`,
`parking_access_type`. `parking_segments` enthält nur Parkstreifen; Verbote stehen in
`parking_lanes`. Wer das Schema fest einträgt, muss `processing` durch `legacy` ersetzen.

## Erster Vergleich

Nord-Neukölln, OSM-Stand August 2024, gegen einen alten Berlin-Export vom März 2023:

| | Alt | Neu |
|---|---|---|
| Länge der Parkstreifen | 85,6 km | 80,5 km |
| Kapazität | 17.566 | 16.131 |

Im Median je Straße liegt die neue Kapazität bei 99 % der alten. Mehrere der größten Abweichungen
(Columbiadamm, Schillerpromenade, Neckarstraße) haben separat erfasste Flächen, die noch fehlen.
Das ist nur eine Plausibilitätsprüfung: Datenstand und Programmversion unterscheiden sich. Die
eigentliche Referenz (`local_dev` mit den offenen Änderungen) ist noch zu erzeugen.
