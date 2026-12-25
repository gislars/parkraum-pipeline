# 0025: PostgreSQL 19 mit eigenem Volume je Hauptversion

Status: angenommen, Dezember 2026

## Kontext
PostgreSQL 19 ist seit November 2026 stabil, PostGIS unterstützt es ab 3.7. Mit Berlin als Datensatz lieferten 17 und 19
dieselben Zeilen, Längen, Kapazitäten und IDs. Die Rechenzeiten lagen nah beieinander, die Straßensuche war mit 19
etwas langsamer (Median 35 statt 27 ms). Schneller wird das Projekt durch den Wechsel also nicht, er spart einen
späteren Umstieg mit größerem Bestand.

## Entscheidung
- **Image** `postgis/postgis:19-3.7-alpine`, auch für die Tests.
- **Volume** `db19` statt `db`, eingehängt unter `/var/lib/postgresql`. Ab Version 18 verlangt das Image diesen Pfad,
  und eine neue Hauptversion kann die Dateien der alten nicht lesen. Mit eigenem Namen bleibt der alte Bestand für
  den Rückweg unberührt.
- **Einstellungen** bleiben. Mehr Speicher brachte mit Berlin nichts Messbares. `random_page_cost` unter 4, sonst für
  SSDs üblich, bremst die Stufe `050_cutout` deutlich.

## Folgen
Die neue Datenbank ist leer: `make import` ausführen, die Regionen neu anlegen und `make process` starten. Vorher zeigt
`make region` die bisherigen Regionen mit ihrer Quelle. Einen Weg, den alten Bestand zu übertragen, gibt es bewusst
nicht, denn alles entsteht aus der OSM-Datei neu.

Das alte Volume löscht `docker volume rm parkraum_db`, sobald es niemand mehr braucht.
