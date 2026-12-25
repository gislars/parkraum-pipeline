# 0023: Nur geänderte Kacheln verlieren ihre Gültigkeit

Status: angenommen, Dezember 2026

## Kontext
Webserver und Browser speichern Kacheln. Mit einer festen Dauer zeigte die Karte nach einer Berechnung noch alte
Daten. Alle Kacheln bei jedem Ergebnis zu verwerfen, wäre bei `make follow` nach jedem Lauf nötig, obwohl sich meist
nur wenige Straßen ändern.

## Entscheidung
- **Vergleich:** Beim Veröffentlichen vergleicht `changed_tiles.sql` alte und neue Zeilen. Eine Kartenkachel gilt als
  geändert, wenn sie oder ihr Rand den Umriss einer geänderten, neuen oder gelöschten Zeile berührt. Lieber eine
  Kachel zu viel als eine zu wenig.
- **Zoomstufen:** Kennungen gibt es bis Zoom 15. Höhere Stufen richten sich nach der Kachel, in der sie liegen.
- **Ablage:** Je geänderter Kachel ein symbolischer Link in `output/downloads/.tile-version`, dessen Ziel die Kennung
  ist. Er lässt sich in einem Schritt austauschen und braucht keinen weiteren Dienst.
- **Webserver:** `web/tiles.js` liest den Link bei jeder Anfrage. Die Kennung gehört zum Schlüssel im Zwischenspeicher
  und geht als `ETag` an den Browser, der damit nachfragt, ob seine Kopie noch gilt.
- **Statistik:** Neue Kennzahlen und Regionen betreffen nur die Ebenen, die sie zeigen. Neue Spalten oder eine
  entfernte Region machen alle Kacheln ungültig.
- **Abbruch:** Endet ein Lauf genau zwischen Ergebnis und Kennung, bleiben Kacheln bis zu zwei Stunden alt. Danach
  laufen beide Speicher von selbst ab.

## Folgen
- Dieselben Daten neu zu berechnen verwirft keine Kachel. Der Vergleich kostet etwa 3 % Rechenzeit.
- Kleine Zoomstufen ändern sich fast bei jedem Lauf, weil eine Kachel dort ein großes Gebiet zeigt.
- Das Image des Webservers enthält zusätzlich das Skriptmodul von nginx.
- Liest eine View neue Tabellen oder reicht sie über den Umriss ihrer Zeile hinaus, muss `changed_tiles.sql`
  das berücksichtigen. `test_tile_version.py` vergleicht dazu den Inhalt aller Kacheln.
