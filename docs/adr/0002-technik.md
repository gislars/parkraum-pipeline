# 0002: osm2pgsql, PostGIS und reines SQL

Status: angenommen, Dezember 2026

## Kontext
Die Berechnung besteht fast nur aus Geometrieoperationen auf großen Tabellen.

## Entscheidung
osm2pgsql importiert, nummerierte SQL-Dateien rechnen, ein kleines Python-Programm steuert den
Ablauf. dbt wurde geprüft: Es würde Abhängigkeiten und Tests ordnen, bringt bei wenigen linearen Stufen
aber mehr Konzepte als Nutzen.

## Folgen
Wenige Abhängigkeiten, SQL lässt sich direkt in der Datenbank ausprobieren. Die Reihenfolge ergibt
sich aus den Dateinummern. Werden es deutlich mehr oder verzweigte Stufen, ist dbt neu zu bewerten.
