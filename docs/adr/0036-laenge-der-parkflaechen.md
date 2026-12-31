# 0036: Parkflächen abseits des Bordsteins behalten ihre Länge

Status: angenommen, Dezember 2026. Ergänzt [0009](0009-parkflaechen.md) und
[0033](0033-richtung-der-parkflaechen.md).

## Kontext
Eine Parkfläche zählt mit der Länge, die auf den nächsten Bordstein fällt. Liegt sie quer zur Straße, ist das nur ihre
Tiefe: In der Schönstraße in Berlin standen 14 erfasste Stellplätze auf 6 statt 32 m. Dasselbe gilt, wenn die Straße
endet und die Fläche weiterreicht, etwa am Hendrichplatz. Ohne erfasste Anzahl waren es dadurch viel zu wenige
Stellplätze.

## Entscheidung
- **Längskante:** Liegt weniger als der Anteil `area_kerb_share` (60 %) der Fläche am Bordstein, folgt ihr Streifen der
  eigenen Längskante, von beiden der näher an der Straße. Straße und Straßenseite bleiben dieselben.
- **Nur gerade Flächen mit einer Reihe:** Die Fläche füllt ihr umschließendes Rechteck fast aus
  (`area_straight_share`), und ihre Tiefe passt zur Ausrichtung (`area_row_min_depth`, `area_row_max_depth`). Sonst wäre
  die längere Seite womöglich nur die Tiefe eines breiten Stellplatzes, etwa für Behinderte.
- **Ab 60 % bleibt es wie bisher:** Zwischen 60 und 80 % trifft die ganze Länge die erfasste Anzahl schlechter.

## Folgen
In Berlin betrifft das 96 Flächen. 29 davon haben eine erfasste Anzahl, damit lässt sich die Berechnung prüfen:

| | bisher | jetzt |
|---|---|---|
| berechnet, erfasst sind 125 | 42 | 125 |
| genau getroffen | 6 von 29 | 21 von 29 |

Auf den 67 Flächen ohne erfasste Anzahl stehen damit rund 560 statt 117 Stellplätze. Flächen mit Aussparungen sind in
beiden Zahlen nicht enthalten. In Nord-Neukölln kommen 5 von 26.366 Stellplätzen hinzu.

## Ergänzung: Straße biegt um die Fläche ab
Biegt die Straße um eine Fläche herum ab, fallen deren Ecken auf verschiedene Seiten der Kurve. Der Streifen lief dann um
die Fläche herum, bei Way 1395554415 in Berlin 57 m für eine 6 m lange Fläche. Oder er folgte ihrer Schmalseite. Ist er
länger als die Längskante geteilt durch `area_straight_share`, folgt er deshalb ebenfalls ihr. Eine Mindesttiefe braucht
es dafür nicht, denn länger als die Fläche ist er nie richtig.

In Berlin bekommen damit 25 Flächen einen anderen Streifen, zwei davon hatten bisher gar keinen. Weil die Anzahl seit
[0040](0040-stellplaetze-der-parkflaechen.md) aus der Fläche folgt, ändert sie sich sonst nirgends. Bei sieben
Flächen bleibt der Streifen mehr als 30 % zu lang: Sie sind gebogen, eckig oder tiefer als eine Reihe.

Führt eine Straße wie ein U um eine Parkinsel (`location=median`), gilt das auch für tiefere Flächen mit mehreren Reihen. In
Berlin betrifft das Way 154384097: Ihr Streifen ist jetzt 39 statt 11 m lang, die 18 Stellplätze stehen in OSM.

## Grenzen
Eckige und gebogene Flächen, die nur teilweise am Bordstein liegen, bleiben zu kurz, etwa in der Stockholmer Straße.
