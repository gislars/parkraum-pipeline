# 0017: Versetztes Parken zählt zur Hälfte

Status: angenommen, Dezember 2026

## Kontext
In manchen schmalen Straßen darf beidseitig geparkt werden, aber nebeneinander ist kein Platz. Die Fahrzeuge
stehen abschnittsweise links oder rechts. OSM kennzeichnet das mit
[`parking:both:staggered=yes`](https://wiki.openstreetmap.org/wiki/Key:parking:both:staggered), alle anderen
Tags stehen dort so, als wären beide Seiten voll. Bisher zählten solche Straßen deshalb doppelt (Issue
[#21](https://github.com/osmberlin/osm-parking-processing/issues/21)).

## Entscheidung
- **Wann:** Der Tag steht am Way, und auf beiden Seiten ist Parken erfasst. Ist nur eine Seite zum Parken da,
  zählt sie voll.
- **Kapazität:** Auf jeder Seite zählt jedes zweite Fahrzeug, links und rechts abwechselnd. Eine erfasste
  Kapazität wird ebenso halbiert.
- **Länge:** Beide Parkstreifen bleiben ganz erhalten, denn Parken ist auf beiden Seiten erlaubt.
  `is_staggered` kennzeichnet sie.
- **Ohne den Tag** zählt eine Straße weiter voll. Lässt beidseitiges Längsparken laut `width` weniger als 2 m
  Fahrgasse frei, meldet `api.tag_issue` das als `lane_too_narrow`. Zwischen 2 und 2,5 m können die Angaben
  stimmen, der Hinweis bliebe dann für immer stehen. Daraus abgeleitet wird nichts, und der Hinweis schlägt den Tag
  auch nicht vor: Oft ist nur `width` falsch erfasst, und der Tag würde den Fehler bloß verdecken.
- **Schräg oder quer** wird nicht versetzt geparkt, in Berlin betrifft der Tag bei 1.190 von 1.191 Ways zwei Seiten mit
  Längsparken. Bleiben daneben weniger als 2 m, meldet auch das `lane_too_narrow`: Einparken ließe sich dort
  nicht. Brauchen die Parkstreifen mehr Platz, als `width` hergibt, meldet das `parking_beyond_width`.

Verworfen: nur die Seite mit mehr Plätzen zu zählen. Die Summe wäre fast gleich, aber alle Fahrzeuge stünden
auf einer Seite.

## Folgen
In Berlin (Dezember 2026) betrifft das 1.181 Ways mit 34.311 statt 68.701 Stellplätzen. Insgesamt sinkt die
Zahl an der Straße um 2,9 % auf 1.150.250. Gemeldet werden 146 schmale Straßen ohne den Tag und 100,
deren Parkstreifen nicht in die Breite passen.

Liegt auf beiden Seiten verschieden viel Verbotenes, stehen sich die Fahrzeuge nicht mehr genau versetzt
gegenüber. Die Summe bleibt etwa die Hälfte.

Nicht ausgewertet: `staggered` für nur eine Seite (4 Ways in Berlin), dessen Bedeutung laut Wiki umstritten
ist. Manche Mapper meinen mit dem Tag auch lockeres Parken in breiten Straßen; auch diese werden halbiert.
