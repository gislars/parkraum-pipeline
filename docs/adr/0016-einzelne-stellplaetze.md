# 0016: Einzelne Stellplätze ersetzen ein Stück Parkstreifen

Status: angenommen, Dezember 2026

## Kontext
Manche Stellplätze sind als Punkt an der Straße erfasst, vor allem Behindertenparkplätze (Issue
[#2](https://github.com/osmberlin/osm-parking-processing/issues/2)). Sie haben eigene Regeln, aber keine
Länge. Eine verbindliche Länge für Behindertenparkplätze am Bordstein haben wir für kein Bundesland gefunden:

- Die Bauordnungen der Länder regeln Plätze abseits der Straße, überall mit mindestens 3,50 m Breite.
- Für die Straße nennt die Verwaltungsvorschrift zu § 45 StVO bundesweit die DIN 18040-3.
- Leitfäden aus Baden-Württemberg und Bayern empfehlen längs 7,00 m, bei Einstieg von hinten 7,50 m.
- In Berlin sind Behindertenplätze längs im Median 6,03 m lang eingezeichnet (1.407 Flächen), quer 3,49 m
  breit (516 Flächen).

## Entscheidung
- **Was zählt:** `amenity=parking` und `amenity=parking_space` mit einer Lage an der Straße (`lane`,
  `street_side`, `on_kerb`, `half_on_kerb`, `shoulder`), als Punkt höchstens 6 m vom Bordstein entfernt.
- **Wirkung:** Der Platz wird ein eigenes Segment mit eigenen Regeln und `node_id`. Der Parkstreifen
  geht davor und dahinter weiter, wie bei Parkflächen ([ADR 0009](0009-parkflaechen.md)).
- **Länge:** `capacity` mal Fahrzeugabstand, ohne Angabe ein Platz. Behindertenplätze sind bundesweit
  7,0 m lang, quer 3,5 m und schräg 4,33 m breit (bei 54°). Längs folgt das den Empfehlungen, nicht dem Bestand.
- **Ausrichtung** ohne eigene Angabe wie im Parkstreifen, sonst parallel.
- **Flächen** behalten ihre eingezeichnete Länge.
- **Nichts doppelt:** In oder neben einer Parkfläche und auf einem Parkplatz ist ein einzelner Stellplatz
  schon mitgezählt.
- **`parking_space=disabled` und `charging`** gelten als Einschränkung, auch abseits der Straße.

## Folgen
In Berlin (Dezember 2026) sind es 34 Punkte mit 39 Stellplätzen, davon 20 für Behinderte, und 10 Flächen. Je
Punkt kann im Parkstreifen etwa ein normaler Stellplatz entfallen. Punkte ohne Bordstein in der Nähe meldet
`api.tag_issue` als `area_without_road`.

Ladesäulen neben dem Parkstreifen behandelt [ADR 0022](0022-ladesaeulen.md). Nicht ausgewertet:
`capacity:disabled`. Punkte mit `parking=surface`
oder ohne Lage bleiben Stellplätze abseits der Straße.
