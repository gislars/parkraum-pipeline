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
- **Ohne den Tag** zählt eine Straße weiter voll. Lässt beidseitiges Parken laut `width` weniger als 2,5 m
  Fahrgasse frei, meldet `api.tag_issue` das als `lane_too_narrow`. Daraus abgeleitet wird nichts, denn
  `width` ist neben Parkbuchten oft falsch erfasst.

Verworfen: nur die Seite mit mehr Plätzen zu zählen. Die Summe wäre fast gleich, aber alle Fahrzeuge stünden
auf einer Seite.

## Folgen
In Berlin (Dezember 2026) betrifft das 1.181 Ways mit 34.311 statt 68.701 Stellplätzen. Insgesamt sinkt die
Zahl an der Straße um 2,9 % auf 1.150.250. Gemeldet werden 475 schmale Straßen ohne den Tag.

Liegt auf beiden Seiten verschieden viel Verbotenes, stehen sich die Fahrzeuge nicht mehr genau versetzt
gegenüber. Die Summe bleibt etwa die Hälfte.

Nicht ausgewertet: `staggered` für nur eine Seite (4 Ways in Berlin), dessen Bedeutung laut Wiki umstritten
ist. Manche Mapper meinen mit dem Tag auch lockeres Parken in breiten Straßen; auch diese werden halbiert.
