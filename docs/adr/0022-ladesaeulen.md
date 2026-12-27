# 0022: Ladesäulen reservieren den Parkstreifen neben sich

Status: angenommen, Dezember 2026

## Kontext
Plätze zum Laden sind in OSM oft nur an der Säule zu erkennen (`amenity=charging_station`). Der Parkstreifen
davor hat keine eigene Angabe und galt als normaler Parkraum, etwa vor der Cantianstraße 14 in Berlin.

In Berlin (Dezember 2026) stehen 1.237 Säulen höchstens 6 m von einem Parkstreifen und nicht auf einem Parkplatz:

- Neben 56 % sind Ladeplätze eigens erfasst, fast immer höchstens 6 m entfernt.
- Bei 85 % davon stimmt `capacity` mit der Zahl der Ladeplätze überein. Ohne `capacity` sind es meist 2 Plätze.
- Bei den Laternen von ubitricity sind es nur 14 %. Dort wird meist im normalen Parkstreifen geladen.

## Entscheidung
- **Was zählt:** Säulen als Punkt, an denen jeder mit dem Auto laden darf, höchstens `point_reach_m` vom
  Bordstein. Nicht dazu gehören Laternen (`highway` oder `support` mit `street_lamp`, Betreiber ubitricity),
  Säulen nur für andere Fahrzeuge, in Gebäuden, für Kunden oder auf einem Parkplatz.
- **Wirkung:** Ein Stück des Parkstreifens wird ein eigenes Segment mit `charging` in `restrictions` und der
  Säule als `node_id`. Gebühr, Zone und alle übrigen Regeln bleiben die des Streifens.
- **Anzahl:** `capacity:motorcar`, sonst `capacity`, sonst `charging_capacity`. Werte über
  `charging_max_capacity` gelten nicht: In Berlin steht dort dreimal 11 oder 22, wohl die Leistung in kW. Die
  Plätze gelten als geschätzt, weil die Angabe von der Säule stammt.
- **Erfasstes geht vor:** Liegt in `charging_reach_m` ein erfasster Ladeplatz, bleibt die Säule ohne Wirkung.
  Ebenso in eigens erfassten Parkflächen und an Streifen, die schon anders reserviert sind.
- **Dichte Säulen:** Überschneiden sich ihre Plätze, liegen sie als ein Segment nebeneinander.
- **Keine Meldung** in `api.tag_issue`: Die Plätze sind berechnet, und ob vor Ort eigene erfasst werden könnten, ist
  nicht zu erkennen. Welche Segmente so entstanden sind, zeigt `node_id`.

Anders als Carsharing-Stationen ([ADR 0019](0019-carsharing.md)), die meist nur den Ort markieren, stehen
Ladesäulen unmittelbar an ihrem Platz und nennen dessen Zahl.

## Folgen
In Berlin (Dezember 2026) werden so 435 weitere Stellplätze zu Ladeplätzen, zusätzlich zu 1.505 erfassten.
Die Zahl aller Stellplätze ändert sich kaum (unter 0,01 %).

Es bleibt eine Annahme: Nicht jede Säule hat reservierte Plätze, und ihre genaue Lage ist geschätzt. Genauer
wird es, wenn die Plätze in OSM mit `restriction=charging_only` eingetragen sind.

Nicht ausgewertet: Säulen als Fläche (in Berlin 75, meist abseits der Straße), `man_made=charge_point` und
zeitliche Beschränkungen an der Säule.
