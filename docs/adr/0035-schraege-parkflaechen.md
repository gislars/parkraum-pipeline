# 0035: Schräge Parkflächen folgen ihrer Kante an der Straße

Status: angenommen, Dezember 2026. Ergänzt [0006](0006-kapazitaet.md), [0009](0009-parkflaechen.md) und
[0033](0033-richtung-der-parkflaechen.md). Die Anzahl der Stellplätze regelt jetzt
[0040](0040-stellplaetze-der-parkflaechen.md).

## Kontext
Flächen mit Schrägparken sind meist als Parallelogramm gezeichnet. Auf den Bordstein übertragen, reichten sie von der
vordersten bis zur hintersten Ecke. Der Streifen war dadurch im Mittel 3,2 m zu lang, und benachbarte Flächen
überlappten sich, etwa in der Saltykowstraße in Berlin.

## Entscheidung
- **Länge:** Es zählt nur die Längskante an der Straße. Beide Längskanten sind fast gleich lang, diese passt zur Lage am
  Bordstein.
- **Welche Flächen:** solche mit `orientation=diagonal` und vier Ecken, deren Längskante höchstens rund 30° von der
  Straße abweicht und mindestens 80 % so lang ist wie die gegenüber (oder umgekehrt). Kleine Knicke und leichte Bögen
  zählen nicht als Ecke. In Berlin werden dadurch 57 % der schrägen Streifen um mehr als 0,3 m kürzer.
- **Alle anderen** behalten ihre ganze Ausdehnung, etwa mit abgeschnittener Ecke. Ebenso, wenn von der Kante weniger als
  `min_segment_m` am Bordstein liegt, zum Beispiel am Ende der Straße. Sonst entfiele die Fläche ganz.
- **Stellplätze:** Was schräg über die Kante hinausragt, gibt dem Fahrzeug am Ende Platz. In der Formel aus ADR 0006
  kommt dieser Überstand deshalb zur Länge hinzu, höchstens Platzbedarf − Abstand / 2 (2,49 m). Bei einem Parallelogramm
  ergibt das genau Kante / 3,1 m, gerundet. Ein Rechteck hat keinen Überstand, dort bleibt es bei der Formel.
  Die Obergrenze ist so gewählt, weil sie zu den erfassten Zahlen passt: Rein geometrisch wären es rund 1,8 m, damit
  läge die Summe voller Parallelogramme 3 % zu niedrig.
- **Aussparungen:** Jedes Ende der Fläche bringt die Hälfte des Überstands. Neben einer Zufahrt oder einem Hindernis fehlt
  dieser Platz: Dort wird Kante / 3,1 m praktisch abgerundet, zwischen zwei Aussparungen gilt die Formel aus ADR 0006.
- **Zweite Reihe:** Ob ein Mittelstreifen tief genug für zwei Reihen ist, ergibt sich ebenfalls aus der Kante.

## Folgen
Vergleich an 674 schrägen Flächen in Berlin mit erfasster Kapazität (4.914 Stellplätze):

| | bisher | jetzt |
|---|---|---|
| Summe | 2,7 % zu hoch | 0,5 % zu niedrig |
| genau getroffen | 34 % | 50 % |
| mittlerer Fehler je Fläche | 1,21 | 0,97 |

Bei den 475 Flächen, deren Streifen kürzer wurde, trifft die Zahl jetzt in 60 statt 37 % der Fälle genau. In Berlin gibt
es dadurch 74 von 1,15 Millionen Stellplätzen weniger: 129 weniger auf schrägen Flächen, 55 mehr an Straßenlinien, die
neben ihnen länger sind. Die Überlappung benachbarter Schrägparkflächen sinkt von 497 auf 117 m. Sieben Mittelstreifen
haben jetzt zwei Reihen.

Die Abweichung der Summe ist zufällig, zwischen −2,8 und +1,8 % ist alles möglich. In Teilgruppen ist sie größer: Steil
gezeichnete Flächen mit 0,5 bis 2,5 m Überstand kommen 8 % zu niedrig heraus (95 Flächen, vorher ähnlich), denn dort
stehen die Fahrzeuge dichter als alle 3,1 m. Lange Flächen ab 64 m und solche mit Aussparungen sind nicht genauer
geworden.

Unterbrechen Baumscheiben eine Reihe, ohne dass sie mit `obstacle:parking=yes` erfasst oder im Umriss ausgespart sind, bleibt
die berechnete Zahl zu hoch. Aussparungen im Umriss zählen seit [ADR 0038](0038-form-der-parkflaechen.md).
