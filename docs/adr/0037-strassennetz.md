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
- **OSM-Fehler bleiben sichtbar.** Das Netz gleicht nichts aus, dafür gibt es `api.tag_issue`.

## Folgen
- Berlin (Dezember 2026) hat 36.221 Abschnitte und 45.371 Kanten, berechnet in rund 35 s. Sie belegen 135 MB. Größere
  Regionen sind nicht gemessen.
- Im Netz liegen 96,4 % der Stellplätze an Straßen. Die übrigen liegen fast alle an Zufahrten.
- Der Ortsteil Neukölln ergibt für sich dieselben Abschnitte, Kennungen und Summen wie als Teil von Berlin.
- Das Netz ist so alt wie der letzte Aufruf, der Zeitpunkt steht in `calculated_at`.
- Eine Kennung ändert sich, wenn jemand den Knoten einer Kreuzung ersetzt oder die Straße umbenennt. Wer eigene Daten
  daran hängt, braucht dann die Koordinaten beider Kreuzungen, sie stehen dabei.
- Eine Region wird in einer UTM-Zone gerechnet. Reicht sie in die nächste, weichen Längen dort leicht ab.

Verworfen: Fortschreiben je Kachel (siehe oben).
