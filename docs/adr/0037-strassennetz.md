# 0037: Straßennetz mit Parkdaten je Region

Status: angenommen, Dezember 2026

## Kontext
Die Pipeline liefert Parkstreifen und Stellplätze, aber keine Antwort auf „Wie viele Stellplätze hat diese Straße
zwischen zwei Kreuzungen?“. OSM teilt Straßen nach Eigenschaften, nicht nach Kreuzungen. Das Netz soll Planenden eine
erste Grundlage geben, für Anordnungen oder Entwürfe reichen die Daten nicht.

## Entscheidung
- **Straßenabschnitt** ist eine Straße zwischen zwei Kreuzungen, beide Richtungsfahrbahnen zusammen. Er endet auch, wo
  Name, Straßentyp oder Einbahnrichtung wechseln. Darunter liegen seine Seiten und die Kanten eines Netzes, in dem die
  Fahrbahnen getrennt sind.
- **Kreuzungsstücke:** Stücke ohne Stellplätze unter `network_connector_m` gehören zur Kreuzung, bis
  `network_junction_m` auch solche, deren Enden schon zu derselben Kreuzung gehören. Sie bleiben im Netz, sind aber
  keine Abschnitte.
- **Zufahrten** (`highway=service`) bleiben draußen, sie würden Straßen an jeder Einfahrt zerteilen.
- **Als Ganzes je Region** berechnet, auf Abruf wie die Statistik ([ADR 0020](0020-statistik.md)). Abschnitte sind bis
  zu 6 km lang und hängen über Kreuzungen und zweite Fahrbahnen zusammen. Je Kachel müsste jede Änderung alle
  Beteiligten finden.
- **Kennungen** bestehen aus den OSM-Knoten beider Enden und dem Straßennamen. Sie überstehen es, wenn Ways geteilt oder
  umgedreht werden. Verbinden mehrere Stücke dieselben Knoten, kommt ihre Himmelsrichtung dazu.
- **Unabhängig von der Region:** Reicht ein Abschnitt über die Grenze, lädt die Berechnung ihn ganz. Er steht in der
  Region, in der die Mitte seiner längsten Kante liegt.
- **Ein GeoPackage je Region** (`street_network_<Region>.gpkg`) mit allen Ebenen, weil sie über Kennungen
  zusammengehören. Stile für QGIS und die Beschreibung jeder Spalte liegen darin.
- **OSM-Fehler bleiben sichtbar.** Das Netz gleicht nichts aus, dafür gibt es `api.tag_issue`.

## Folgen
- Gemessen mit Daten vom Dezember 2026:

  | Region | Abschnitte | Stellplätze im Netz | Rechenzeit | Datei |
  |---|---|---|---|---|
  | Berlin | 36.221 | 1.111.687 | 35 bis 45 s | 132 MB |
  | Hamburg | 25.946 | 152.940 | 23 s | 62 MB |
  | Saarland | 41.734 | 23.363 | 25 s | 84 MB |

- In der Datenbank belegt Berlin 135 MB, nach mehreren Läufen rund 255 MB, bis PostgreSQL alte Zeilen aufräumt.
- In Berlin und Hamburg liegen rund 97 % der Stellplätze an Straßen im Netz, im Saarland 91 %. Die übrigen liegen fast
  alle an Zufahrten, die Beschreibung der Datei nennt beide Zahlen.
- Der Ortsteil Neukölln ergibt für sich dieselben Abschnitte, Kennungen und Summen wie als Teil von Berlin, ebenso der
  Bezirk Altona als Teil von Hamburg.
- Autobahnen und Schnellstraßen fehlen, `osm.road` enthält sie nicht.
- Das Netz ist so alt wie der letzte Downloads-Lauf, der Zeitpunkt steht in `calculated_at`.
- Eine Kennung ändert sich, wenn jemand den Knoten einer Kreuzung ersetzt oder die Straße umbenennt. Wer eigene Daten
  daran hängt, braucht dann die Koordinaten beider Kreuzungen, sie stehen dabei.
- Eine Region wird in einer UTM-Zone gerechnet. Reicht sie in die nächste, weichen Längen dort leicht ab.

Verworfen: Fortschreiben je Kachel (siehe oben) und eine eigene Datei je Ebene.
