# 0019: Carsharing-Plätze zählen mit, Stationen nicht

Status: angenommen, Dezember 2026

## Kontext
Am Straßenrand sind einzelne Plätze für Carsharing reserviert (Issue
[#98](https://github.com/osmberlin/osm-parking-processing/issues/98)). OSM kennt dafür zwei Objekte: den
Parkplatz mit `car_sharing=designated` und die Station `amenity=car_sharing`. Die Station markiert meist nur
den Ort. In Berlin liegen 22 Stationen, die als Punkt erfasst sind, höchstens 6 m vom Bordstein, bei 17 davon
sind die Plätze daneben eigens erfasst. Ob eine Station an der Straße oder auf einem Hof liegt, sagt keine der
42 Berliner Stationen mit einem Tag.

## Entscheidung
- **Reservierte Plätze** zählen zur Kapazität und tragen die Klasse `car_sharing`
  ([ADR 0014](0014-parkregeln.md)). Als Fläche oder Punkt erfasst ersetzen sie den Parkstreifen
  ([ADR 0009](0009-parkflaechen.md), [ADR 0016](0016-einzelne-stellplaetze.md)). Wer sie nicht mitzählen
  will, filtert nach der Klasse.
- **Stationen** zählen nicht und sperren nichts, auch nicht mit `capacity`.
- **Meldung** `car_sharing_without_space`: Eine Station liegt höchstens 6 m von einem Parkstreifen, und in 15 m
  Umkreis ist kein Carsharing-Platz erfasst. Stationen auf einem Parkplatz sind ausgenommen.

Verworfen: Stationen mit Kapazität als Plätze am Bordstein zu werten. In Städten, die nur Stationen erfassen,
käme das der Wirklichkeit vielleicht näher, wäre aber geraten.

## Folgen
In Berlin (Dezember 2026) sind 240 Stellplätze an der Straße und 30 auf Parkplätzen für Carsharing reserviert.
Gemeldet werden 2 Stationen. Die Zahl der Stellplätze ändert sich nicht.

Nicht ausgewertet: `capacity:car_sharing` (bundesweit 80 Objekte).
