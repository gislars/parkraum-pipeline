# 0038: Einschnitte und spitze Enden von Parkflächen abziehen

Status: angenommen, Dezember 2026. Ergänzt [0006](0006-kapazitaet.md), [0009](0009-parkflaechen.md) und
[0035](0035-schraege-parkflaechen.md). Anzahl und Hinweis zur Anzahl regelt jetzt
[0040](0040-stellplaetze-der-parkflaechen.md).

## Kontext
Bei eingezeichneten Parkflächen zählte bisher nur die Länge am Bordstein. In der Herrfurthstraße in Berlin kamen so 15
Stellplätze heraus, obwohl zwei Einschnitte im Umriss die Reihe unterbrechen. Auch ein 1 m schmaler Streifen bekam
Stellplätze.

## Entscheidung
Gemessen wird die Tiefe jeder Fläche quer zu ihrem Parkstreifen. Beispiele mit Maßen stehen in
[Parkflächen](../parkflaechen.md).

- **Übliche Tiefe:** an 20 Stellen entlang der Straße gemessen, es gilt der 60-%-Wert. Vorher wird der Umriss so gerade
  geschoben, dass er am kürzesten ist: Aus einem Parallelogramm wird ein Rechteck mit derselben Tiefe und derselben
  Kante an der Straße, nur die schrägen Seiten werden kürzer.
- **Einschnitt:** Stelle mit weniger als 70 % der üblichen Tiefe derselben Fläche. Sie wird abgezogen.
- **Spitzes Ende:** Anfang oder Ende mit weniger als der halben üblichen Tiefe, beim Längs- und Querparken. Beim
  Schrägparken gehören schräge Enden zur Aufstellung, dort gilt ADR 0035.
- **Grenzen:** Abgezogen werden nur Stellen von 0,5 bis 10 m Länge. Kürzere liegen in der Ungenauigkeit des Umrisses, bei
  längeren hat die Fläche zwei Tiefen. Die Abzüge nehmen einer Fläche nie den letzten Stellplatz.
- **Durchgehend schmal gezeichnet:** Die Anzahl bleibt. Unter 80 % der nötigen Tiefe gibt es einen Hinweis zu OSM-Daten.
  Auch die nötige Tiefe ist quer zur Straße gemeint: Ein 4,4 m langes Auto reicht im Winkel von 54° nur
  4,4 m × sin 54° = 3,56 m weit. Das gilt für seine Mittellinie, die Ecken dürfen überstehen.
- **Unter 1,4 m Tiefe** wird kein Stellplatz berechnet: Ein Auto ist 1,8 m breit, 0,4 m sind Ungenauigkeit des Luftbilds.
- **Erfasste Anzahl:** `capacity` gilt immer. Weicht sie um mindestens zwei Plätze ab, gibt es einen Hinweis.

Das Fahrzeug bleibt überall 4,4 × 1,8 m groß.

## Warum das Geradeschieben die Tiefe erhält
Der Punkt (x, y), mit y quer zur Straße, wandert nach (x − k·y, y).

1. y bleibt gleich, also auch die Tiefe. Die Determinante der Abbildung ist 1, also bleibt auch der Flächeninhalt gleich.
2. Die Länge entlang der Straße hängt stückweise linear und konvex von k ab. Am kleinsten ist sie deshalb an einem Knick,
   und der liegt immer bei der Schräge einer Kante der konvexen Hülle. Nur diese Werte werden probiert.
3. Ein Parallelogramm mit Kante b, Tiefe h und Schräge s ist danach b + |s − k|·h lang, am kürzesten also bei k = s.
   Dann ist es ein Rechteck, und jede Messstelle trifft die volle Tiefe h.
4. Verkürzt das Schieben um weniger als 5 %, unterbleibt es. Dann treffen höchstens 2 der 20 Messstellen ein schräges
   Ende, und der 60-%-Wert ist trotzdem h.

Exakt ist die Tiefe damit für Parallelogramme an geraden Streifen, deren Seiten mindestens 27° zur Straße stehen
(Schräge bis 2). Für gebogene Streifen gilt der Beweis nicht.

## Verworfen
- **Feste Mindesttiefe je Aufstellung:** Viele Flächen sind etwas schmaler gezeichnet als ein Auto lang ist, weil es über
  den Bordstein ragt oder der Umriss ungenau ist. Rund 12 % der berechneten Stellplätze auf Parkflächen fielen weg.
- **Tiefe messen, ohne die Schräge herauszurechnen:** Schräge Flächen für ein bis zwei Autos bestehen fast nur aus
  schrägen Enden und kamen viel zu flach heraus, Way 1413345835 mit 2,8 statt 4,5 m. In Berlin waren 53 von 57 Hinweisen
  zu schmalen schrägen Flächen falsch. Mehr Messstellen ändern daran nichts, höhere Prozentwerte zu wenig, und sie
  übersehen bei ungenauen Umrissen Flächen, die wirklich zu schmal sind.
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
- Dreiecke und Flächen mit zwei Tiefen haben keine eindeutige übliche Tiefe.
- Liegt eine Fläche schief zu ihrem Parkstreifen, weicht die Tiefe ab, bei schrägen Flächen um bis zu 14 % bei 10°
  Verdrehung und 54° Schräge. In Berlin liegen 6 von 1.110 ausgewerteten schrägen Flächen mehr als 5° schief.
- Kurze Flächen, die flacher als 27° zur Straße stehen, kommen zu schmal heraus. Unter 40° kann ein Hinweis falsch sein,
  weil immer mit 54° gerechnet wird. In Berlin steht keine ausgewertete Fläche unter 27° und acht stehen unter 40°, keine
  davon wird falsch gemeldet.
- Wo der Umriss sich selbst schneidet, bleibt es bei der Länge.

## Ergänzung: Enden bei zwei Reihen
Stehen auf einem Mittelstreifen zwei Reihen, ist ein schräges oder abgestuftes Ende für beide verschieden lang. Bisher
reichten beide Streifen bis zur äußersten Ecke. Bei Way 35269674 in Berlin ragte die untere Reihe 1,9 m hinaus, ein
Stellplatz lag außerhalb der Fläche. Jetzt endet jeder Streifen dort, wo seine Hälfte der Fläche endet, gemessen in deren
Mitte. Das Reststück heißt ebenfalls `pointed_end`, Grenzen sind wieder `area_gap_min_m` und `area_gap_max_m`. Schräge Flächen
mit vier Ecken sind ausgenommen: Dort zählt schon die Kante an der Straße ([0035](0035-schraege-parkflaechen.md)).

In Berlin sind 17 der 44 zweireihigen Inseln betroffen. Auf 9 davon sind es zusammen 25 Stellplätze weniger, auf den
übrigen rücken nur die Plätze zusammen.
