# 0011: Haltestellen sperren nur ihre eigene Straßenseite

Status: angenommen, Dezember 2026

## Kontext
Vor und hinter einem Haltestellenschild (Zeichen 224) ist Parken auf 15 m verboten. In Berlin liegen
4.284 von 6.509 Bushaltestellen genau auf der Straßenlinie. Die alte Pipeline sperrte dort beide Seiten,
auch wenn gegenüber keine Haltestelle ist (bis zu 3.100 Stellplätze).

## Entscheidung
- Gesperrt werden 15 m in beide Richtungen, gemessen vom Punkt am Bordstein. Das gilt auch in
  anschließenden Ways und für ausdrücklich erfasstes Parken.
- Die Seite zeigt die Haltestelle selbst, wenn sie neben der Straße liegt. Liegt sie auf der Linie, zeigt
  sie der nächste Bahnsteig. Fehlt er, wird nichts gesperrt. `stop_without_side` meldet das, wo ein Parkstreifen in
  der Nähe ist, denn sonst ändert die Seite nichts.
- Bahnsteige von U-Bahn und Eisenbahn und andere unter der Straße zeigen keine Seite. Sie liegen oft genau unter
  oder als Hochbahn über der Haltestelle und wären sonst der nächste.
- Straßenbahnen zählen nur, wenn ihr Bahnsteig am Bordstein liegt, nicht in der Straßenmitte (#97).
- Zeichen 224 ohne Haltestellen-Tag zählt wie eine Bushaltestelle (#92).
- Zufahrten (`highway=service`) ziehen eine Haltestelle nur an, wenn sie darauf liegt oder keine andere
  Straße nah ist.
- Parkbuchten (`street_side`) und Parkflächen bleiben unverändert, dort ist der Platz schon eingezeichnet.

## Folgen
In Berlin (Dezember 2026) entfallen 4.619 von 1.195.134 Stellplätzen. Nur 4 Haltestellen an Parkstreifen sind ohne
Seite.
Haltestellen, die nur zeitweise bedient werden, sperren ganztägig. Anschließende Ways zählen nur, wenn
sie direkt auf den Way der Haltestelle folgen.
