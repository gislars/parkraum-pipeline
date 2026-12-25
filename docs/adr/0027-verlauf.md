# 0027: Verlauf der Erfassung aus der OSM-Historie

Status: angenommen, Dezember 2026

## Kontext
Die Regionenseite zeigt nur den heutigen Stand. Wie sich die Erfassung des Parkens entwickelt hat, lässt sich aus dem
laufenden Bestand nicht ablesen. Bis etwa 2023 galt außerdem ein anderes Schema (`parking:lane`), das die Berechnung
nicht auswertet.

## Entscheidung
- **Erfassung, nicht Stellplätze:** Gezeigt wird der Anteil der Straßenseiten mit Parkangaben. Mehr erfasste
  Stellplätze sähen aus wie mehr Parkplätze, obwohl nur mehr eingetragen wurde.
- **Altes und heutiges Schema getrennt:** Trägt eine Straßenseite beide, zählt das heutige. Ob es sie beschreibt,
  entscheiden dieselben Lua-Regeln wie beim Import.
- **Vergangenheit einmalig:** `make history` liest sie je Region aus einer Historiendatei von Geofabrik, ab 2021 mit
  einem Wert am Ersten jedes Monats (0 Uhr UTC). Danach hält `make follow` bei jedem Downloads-Lauf den heutigen
  Stand fest. Es bleiben der erste Wert jedes Monats und der neueste.
- **Eine Methode für alle Werte:** `history.sql` misst Vergangenheit und Gegenwart gleich, mit der Länge der Straße. Jede
  Straßenseite zählt in dem Gebiet, in dem ihre Mitte liegt. Es gelten die heutigen Grenzen.
- **Beginn der Zeitachse** je Region: ein halbes Jahr vor dem Monat, in dem die Erfassung erstmals mehr als
  2 Prozentpunkte über dem ersten Wert liegt, abgerundet auf den 1. Januar. Zwei Kalenderjahre bleiben immer
  sichtbar. Bezirke und Stadtteile übernehmen die Achse ihrer Region. Ohne Anstieg steht dort nur ein Satz.
- **Eigene Tabelle `meta.history`** und je Region eine Datei `history.json` neben den Downloads. In `core.sql` würde
  jede Änderung das Ergebnis leeren, und die Vergangenheit ließe sich nicht neu berechnen.
- **Keine Nutzerdaten:** Die Historie nennt Mapper und darf nur für OSM-interne Zwecke dienen. Schon beim Zuschneiden
  fallen Namen, Konten und Changesets weg, gespeichert werden nur Summen je Gebiet und Tag.

## Folgen
- Die Schwellen stehen in `parameters.toml` unter `history`. Sie lösen keine neue Berechnung aus.
- Mit 2 Prozentpunkten beginnen von 20 Regionen eine 2021, 16 im Jahr 2022 und drei 2023. Mit 1 oder 3 Punkten
  verschiebt sich der Beginn bei fünf davon um ein bis zwei Jahre. Eine Region, die erst 2024 oder später begann, ist
  nicht geprüft.
- Der heutige Wert kann leicht von `coverage_percent` abweichen, denn dort zählt die Bordsteinlinie. Angaben im alten
  Schema fehlen dort ganz, die Seite weist darauf hin.
- Eine neue Region hat keine Vergangenheit, bis `make history` für sie läuft. Der Abschnitt erscheint ab einem Jahr.
- Aus der Datei für Deutschland braucht eine Region rund 7,5 GB Arbeitsspeicher und gut zwei Minuten. Die Regionen
  laufen deshalb nacheinander, der Container ist auf 12 GB begrenzt. Auch kleine Auszüge brauchen gut 4 GB, weil
  osmium den Speicher nach der höchsten OSM-ID bemisst.
- Kleine Server lesen die Historie deshalb nicht selbst: `history-save` schreibt die Summen als CSV, `history-load`
  ergänzt sie anderswo. Beides dient auch als Sicherung.

## Verworfen
- **ohsome-API:** liefert ähnliche Werte, verlangt aber einen Schlüssel und macht uns von einem fremden Dienst abhängig.
- **Jahresstände von Geofabrik:** frei zugänglich, aber nur ein Wert im Jahr.
- **Feste Zeitachse für alle Regionen:** Wo später begonnen wurde, wäre das halbe Diagramm leer. Zum Vergleichen lässt
  sie sich auf der Seite einschalten.
