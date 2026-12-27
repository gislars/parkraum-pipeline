# 0014: Parkregeln in Klassen einteilen

Status: angenommen, Dezember 2026

## Kontext
Ob ein Stellplatz kostenfrei, nur für Bewohner oder zeitweise gesperrt ist, verteilt sich in OSM auf viele
Tags. Die Issues [#80](https://github.com/osmberlin/osm-parking-processing/issues/80) und
[#86](https://github.com/osmberlin/osm-parking-processing/issues/86) beschreiben Klassen dafür. Die alte
Pipeline kannte keine zeitweisen Regeln, und `free` fehlte, sobald `access` nicht erfasst war.

## Entscheidung
- **Eingeteilt wird beim Import** in `conditions.lua`, gleich für Straßenseiten und Parkflächen. Die Tags
  bleiben daneben unverändert erhalten.
- **Bewirtschaftung** ist genau ein Wert. Fehlt die Gebühr, ist er `unknown` und nicht `free`, sonst wären
  Lücken in OSM nicht zu erkennen.
- **Einschränkungen** sind Listen mit den Werten aus #80. Zeitweise geltende stehen in einer eigenen Spalte.
  Die Zeiten selbst werden nicht ausgewertet.
- **Reservierte Plätze** sind in `management` nicht erkennbar: Ein Ladeplatz mit `fee=no` ist dort `free`.
  `parking_rule` in `api.segment` fasst beides zusammen und nennt sie `reserved`. Karte und Statistikseite nutzen
  diese Spalte.
- **Zugang** ist genau ein Wert nach #86. `access=private` ohne nähere Angabe heißt `private`, nicht Bewohner.
- **`access=no` mit Freigabe** für Pkw, Behinderte oder Carsharing ist kein Parkverbot. Freigaben nur für
  Busse, Lkw oder Taxis bleiben eines. Eingezeichnete Parkflächen mit solchen Freigaben zählen mit, tragen aber
  `vehicle_restriction` und `access_restriction` und sind damit `reserved`.
- **Eine Höchstparkdauer** sagt nicht, wer parken darf. Kundenparkplätze mit `maxstay` sind deshalb `reserved`.
- **Verbundene Streifen** ([ADR 0013](0013-verbundene-streifen.md)) müssen auch in diesen Klassen und den
  zeitweisen Tags übereinstimmen.

## Folgen
In Berlin (Dezember 2026) sind 67 % der Stellplätze `free`, 18 % `mixed` und 15 % `unknown`. Für 36.702 gilt
zeitweise eine Einschränkung. Durch die Freigaben kommen 12 km Parkstreifen hinzu, insgesamt sind es
1.184.703 Stellplätze (+2.392).

`legacy.parking_segments` fasst alles wieder in `condition_class` und `parking_access_type` zusammen. Dort
sind dauerhafte und zeitweise Einschränkungen nicht unterscheidbar.
