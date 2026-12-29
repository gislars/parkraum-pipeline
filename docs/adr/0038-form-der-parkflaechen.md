# 0038: Einschnitte und spitze Enden von Parkflächen abziehen

Status: angenommen, Dezember 2026. Ergänzt [0006](0006-kapazitaet.md), [0009](0009-parkflaechen.md) und
[0035](0035-schraege-parkflaechen.md).

## Kontext
Bei eingezeichneten Parkflächen zählte bisher nur die Länge am Bordstein. In der Herrfurthstraße in Berlin kamen so 15
Stellplätze heraus, obwohl zwei Einschnitte im Umriss die Reihe unterbrechen. Auch ein 1 m schmaler Streifen bekam
Stellplätze.

## Entscheidung
Gemessen wird die Tiefe jeder Fläche quer zu ihrem Parkstreifen. Beispiele mit Maßen stehen in
[Parkflächen](../parkflaechen.md).

- **Einschnitt:** Stelle mit weniger als 70 % der üblichen Tiefe derselben Fläche. Sie wird abgezogen.
- **Spitzes Ende:** Anfang oder Ende mit weniger als der halben üblichen Tiefe, beim Längs- und Querparken. Beim
  Schrägparken gehören schräge Enden zur Aufstellung, dort gilt ADR 0035.
- **Grenzen:** Abgezogen werden nur Stellen von 0,5 bis 10 m Länge. Kürzere liegen in der Ungenauigkeit des Umrisses, bei
  längeren hat die Fläche zwei Tiefen. Die Abzüge nehmen einer Fläche nie den letzten Stellplatz.
- **Durchgehend schmal gezeichnet:** Die Anzahl bleibt. Unter 80 % der nötigen Tiefe gibt es einen Hinweis zu OSM-Daten.
- **Unter 1,4 m Tiefe** wird kein Stellplatz berechnet: Ein Auto ist 1,8 m breit, 0,4 m sind Ungenauigkeit des Luftbilds.
- **Erfasste Anzahl:** `capacity` gilt immer. Weicht sie um mindestens zwei Plätze ab, gibt es einen Hinweis.

Das Fahrzeug bleibt überall 4,4 × 1,8 m groß.

## Verworfen
- **Feste Mindesttiefe je Aufstellung:** Viele Flächen sind etwas schmaler gezeichnet als ein Auto lang ist, weil es über
  den Bordstein ragt oder der Umriss ungenau ist. Rund 12 % der berechneten Stellplätze auf Parkflächen fielen weg.
- **Rechtecke in den Umriss einpassen:** 20 cm Zeichenfehler änderten beim Längsparken jede vierte Fläche, mit der
  Berechnung aus der Länge sind es 3 %.
- **Erfasste Anzahl überstimmen:** Sie kann falsch sein, wer vor Ort gezählt hat, weiß es aber meist besser.

## Folgen
- In Nord-Neukölln gibt es 81 von 26.371 Stellplätzen weniger, alle auf Parkflächen ohne erfasste Anzahl (vorher 2.962).
- In ganz Berlin sind es auf solchen Flächen rund 1 % weniger, gerechnet ohne Zufahrten und Hindernisse: längs 2,3 %,
  quer 0,5 %, schräg 0,4 %.
- Ein Einschnitt zählt nur, wenn er im Umriss gezeichnet ist. Baumscheiben ohne Aussparung und ohne
  `obstacle:parking=yes` bleiben unbemerkt.
- An spitzen Enden schräger Flächen kann ein Stellplatz zu viel herauskommen, siehe Herrfurthstraße in den Beispielen.
- Wo der Umriss sich selbst schneidet, bleibt es bei der Länge.
