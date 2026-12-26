# 0032: Gerader Bordstein an der Teilung in Richtungsfahrbahnen

Status: angenommen, Dezember 2026. Ergänzt [0008](0008-fahrgasse.md).

## Kontext
Teilt sich eine Straße in zwei Richtungsfahrbahnen, knickt die OSM-Linie von der Mitte zur Seite. Der Bordstein wurde
aus dieser Linie versetzt und lief deshalb ebenso schräg, etwa am Hermannplatz oder an Verkehrsinseln. In
Wirklichkeit läuft er dort meist gerade weiter.

## Entscheidung
- **Außen gerade:** Hinter der Teilung setzt der äußere Bordstein den der ungeteilten Straße fort, in gleicher Richtung
  und gleichem Abstand. Das endet, wo die Fahrbahn wieder in Richtung der Straße führt (`split_min_cosine`), auch
  über mehrere Ways.
- **Nur Knicke:** Führt die Fahrbahn erst nach mehr als `split_reach_m` wieder in diese Richtung, ist es ein eigener
  Verlauf. Liegt ihre Linie dort schon außerhalb der bisherigen Fahrbahn, weitet sich die Straße wirklich. In beiden
  Fällen bleibt der Bordstein wie bisher.
- **Teilung** heißt wie in [ADR 0007](0007-kreuzungen.md): gleicher Name, eine Fahrbahn führt weg, eine kommt an.

## Folgen
Hinter dem geraden Stück springt der Bordstein zur Seite, wenn die Breite der Richtungsfahrbahn anders angenommen
wird. Liegt die Stelle mitten in einem Way, entstehen zwei Segmente, die getrennt gerundet werden. In Nord-Neukölln
entfallen dadurch 6 von 26.363 Stellplätzen.

Die Innenseiten am Mittelstreifen bleiben unverändert.
