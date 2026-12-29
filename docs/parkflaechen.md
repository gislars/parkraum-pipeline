# Stellplätze auf eingezeichneten Parkflächen

Viele Parkbuchten sind in OpenStreetMap als eigene Fläche eingezeichnet. Diese Seite zeigt an echten Flächen aus
Berlin, wie daraus eine Zahl von Stellplätzen wird. Alle Maße und Zahlen stammen aus der Pipeline, Stand Dezember 2026.
Wie das Ergebnis insgesamt entsteht, steht in der [Methodik](methodik.md).

## Die Regeln in Kürze

1. **Ist eine Anzahl erfasst (`capacity`), gilt sie.** Weicht sie um mindestens zwei Plätze von der berechneten ab, gibt es
   einen Hinweis zu OSM-Daten.
2. **Sonst zählt die Länge der Fläche an der Straße.** Abgezogen wird, wo niemand stehen kann: Zufahrten, Querungen,
   Hindernisse, Einschnitte und spitze Enden.
3. **Auf jedes Stück, das bleibt, kommen so viele Autos, wie der Länge nach passen.** Halbe Stellplätze gibt es nicht.
4. **Die Tiefe,** also das Maß quer zur Straße, entscheidet nur, ob überhaupt ein Auto passt. Unter 1,4 m wird kein
   Stellplatz berechnet. Bei schräg gezeichneten Flächen ist sie kürzer als die schräge Seite.

Ein Auto ist immer 4,4 m lang und 1,8 m breit. Diese Maße gelten je Aufstellung:

| Aufstellung | Platz für das erste Auto | jedes weitere | nötige Tiefe |
|---|---|---|---|
| längs | 4,4 m | 5,2 m = 0,8 m Lücke + 4,4 m Auto | 1,8 m |
| schräg (54°) | 4,04 m | 3,1 m, siehe unten | 3,56 m |
| quer | 1,8 m | 2,5 m = 0,7 m Lücke + 1,8 m Auto | 3,9 m |

Das erste Auto braucht nur seinen eigenen Platz. Jedes weitere braucht auch die Lücke zum Auto davor, zum Rangieren oder
Aussteigen. Schräg stehen die Autos ungefähr so weit auseinander wie quer. Weil sie gedreht sind, belegt dieser Abstand
am Bordstein 3,1 m statt 2,5 m. Die Lücken sind feste Annahmen für alle Straßen, vor Ort wird auch enger oder weiter
geparkt.

> Stellplätze = abgerundet((Länge − Platz für das erste Auto) ÷ Platz für jedes weitere) + 1

Quer reichen 3,9 m Tiefe, weil ein Auto 0,5 m über den Bordstein ragen darf.

In den Zeichnungen ist die Parkfläche hellblau, die Straße grau und jedes Auto ein blaues Rechteck in wahrer Größe. Alle
haben denselben Maßstab. Rot wird abgezogen. Gelb ist der Rest, der für ein weiteres Auto nicht reicht. Oben und rechts
stehen die Maße der Fläche, unten die nutzbaren Stücke. Der Pfeil zeigt die Fahrtrichtung auf dieser Straßenseite.

Die Autos stehen hier im Mindestabstand, damit der Rest sichtbar wird. Auf der Karte verteilt die Pipeline sie
gleichmäßig über das ganze Stück. Markierte Parklücken zeigt beides nicht.

## Einfache Flächen

### Längs: Heidelberger Straße

![Parkfläche von 21,3 mal 2,0 m mit vier längs stehenden Autos](parkflaechen/laengs.svg)

Schritt für Schritt:

1. Das erste Auto braucht 4,4 m. Es bleiben 21,3 − 4,4 = 16,9 m.
2. Jedes weitere braucht 5,2 m: 16,9 ÷ 5,2 = 3,2.
3. Abgerundet passen 3 weitere Autos, mit dem ersten sind es **4 Stellplätze**.

Zur Probe: 4 Autos zu 4,4 m und 3 Lücken zu 0,8 m belegen 20 m. Die übrigen 1,3 m sind im Bild gelb, für ein fünftes Auto
wären 5,2 m nötig. Alle weiteren Beispiele rechnen nach demselben Prinzip, nur kürzer geschrieben.

[Way 848079100](https://www.openstreetmap.org/way/848079100)

### Quer: Nossener Straße

![Parkfläche von 29,5 mal 4,1 m mit zwölf quer stehenden Autos](parkflaechen/quer.svg)

(29,5 − 1,8) ÷ 2,5 = 11,1. Abgerundet 11, plus das erste Auto: **12 Stellplätze**. Die Fläche ist 4,1 m tief, ein Auto
4,4 m lang. Das ändert nichts, denn es ragt etwas über den Bordstein.
[Way 600439442](https://www.openstreetmap.org/way/600439442)

### Schräg: Prinzregentenstraße

![Parallelogramm mit 31,7 m langer Kante an der Straße und zehn schräg stehenden Autos](parkflaechen/schraeg.svg)

Die Fläche ist ein Parallelogramm. Sie reicht über 34,6 m, doch an der Straße ist sie nur 31,7 m lang, und diese Kante
zählt. Weil das Auto am Ende schräg über die Kante hinausragen darf, wird hier einfach geteilt: 31,7 ÷ 3,1 = 10,2,
gerundet **10 Stellplätze** ([ADR 0035](adr/0035-schraege-parkflaechen.md)).
[Way 382365135](https://www.openstreetmap.org/way/382365135)

## Einschnitte: Herrfurthstraße

![Parkfläche von 48,5 m Länge mit zwei rot markierten Einschnitten, dazwischen drei, vier und vier Autos](parkflaechen/einschnitte.svg)

Ein Einschnitt ist eine Stelle, an der die Fläche weniger als 70 % ihrer üblichen Tiefe hat. Üblich sind hier 4,3 m,
die Grenze liegt also bei 3,0 m. An zwei Stellen ist die Fläche schmaler. Es bleiben drei Stücke:

| Stück | Rechnung | Stellplätze |
|---|---|---|
| 11,9 m | (11,9 − 4,04) ÷ 3,1 = 2,5 | 3 |
| 16,4 m | (16,4 − 4,04) ÷ 3,1 = 3,98 | 4 |
| 15,5 m | (15,5 − 4,04) ÷ 3,1 = 3,7 | 4 |
| **zusammen** | | **11** |

Ohne die Abzüge wären es 15.

Das mittlere Stück ist ein Grenzfall: Es bleiben 3,05 m übrig, für ein fünftes Auto wären 3,1 m nötig. So genau ist kein
Umriss, in Wirklichkeit können dort auch fünf Autos stehen.

An den beiden äußeren Enden ragen Autos etwas über den Umriss. Beim Schrägparken gehören schräge Enden dazu und werden
nicht abgezogen. Das linke Ende läuft aber gegen die Richtung der Autos spitz zu, dort kann ein Stellplatz zu viel
gezählt sein.
[Way 1164153746](https://www.openstreetmap.org/way/1164153746)

### Platz für ein längs stehendes Auto?

![Ausschnitt: Neben quer stehenden Autos ein rot markierter Einschnitt von 8,7 mal 3,3 m, darin gestrichelt ein längs stehendes Auto](parkflaechen/laengs-im-einschnitt.svg)

In einem Einschnitt könnte ein Auto manchmal noch längs stehen. Dafür müssen 4,4 m Länge und 1,8 m Tiefe durchgehend
frei sein. In Berlin reichen die Maße bei 6 von 174 Einschnitten auf schrägen und queren Parkflächen. Bei dreien davon
ist trotzdem kein Platz:

| Fläche | Aufstellung | Länge des Einschnitts | Tiefe, die bleibt | Was dort steht |
|---|---|---|---|---|
| [Neues Ufer](https://www.openstreetmap.org/way/1410873841) (im Bild) | quer | 8,7 m | 3,3 m | auf der restlichen Fläche nichts erfasst |
| [Lion-Feuchtwanger-Straße](https://www.openstreetmap.org/way/1305518539) | quer | 6,8 m | 2,0 m | auf der restlichen Fläche nichts erfasst |
| [Neue Krugallee](https://www.openstreetmap.org/way/1246176292) | schräg | 6,7 m | 3,2 m | auf der restlichen Fläche nichts erfasst |
| [Leykestraße](https://www.openstreetmap.org/way/568322814), östlicher Einschnitt | quer | 6,6 m | 3,0 m | Fahrradständer und Poller, **kein Platz** |
| [Leykestraße](https://www.openstreetmap.org/way/568322814), westlicher Einschnitt | quer | 6,2 m | 3,0 m | Fahrradständer und Poller, **kein Platz** |
| [Kaiserin-Augusta-Allee](https://www.openstreetmap.org/way/1317137931) | schräg | 5,5 m | 1,9 m | vier Poller im Einschnitt, **kein Platz** |
| zum Vergleich: Herrfurthstraße | schräg | 2,3 und 2,4 m | 2,8 und 2,9 m | zu kurz |

Die Beispiele zeigen, warum die Pipeline dort keinen Stellplatz zählt: Ein Einschnitt ist meist gezeichnet, weil etwas im
Weg ist, und die Maße allein sagen nicht, ob dort jemand parken kann. Mehr als 3 Stellplätze kämen in ganz Berlin nicht
hinzu. Steht an so einer Stelle regelmäßig ein Auto, gehört sie in OSM als eigene Parkfläche mit `orientation=parallel`
eingezeichnet.

## Spitze Enden: Mehrower Allee

![Parkfläche von 29,8 mal 5,0 m, an beiden Enden ist ein spitzes Stück rot markiert, dazwischen zehn quer stehende Autos](parkflaechen/spitze-enden.svg)

Am Anfang und Ende einer Fläche ist die Grenze die halbe übliche Tiefe, hier 2,5 m. Wo die Fläche schmaler ist, werden
links 1,5 m und rechts 1,6 m abgezogen. Es bleiben 26,7 m: (26,7 − 1,8) ÷ 2,5 = 9,9, also **10 Stellplätze**. Ohne die
Abzüge wären es 12. Beim Längsparken gilt dieselbe Regel.
[Way 385315694](https://www.openstreetmap.org/way/385315694)

## Sehr schmale Flächen

### Falsche Ausrichtung erfasst: Fürstenwalder Allee

![Parkfläche von 16,6 mal 2,1 m, sechs quer stehende Autos ragen weit darüber hinaus](parkflaechen/sehr-schmal.svg)

In OSM steht `orientation=perpendicular`, also quer. Dafür braucht ein Auto 3,9 m Tiefe, die Fläche hat nur 2,1 m. Im
Luftbild ist zu sehen, dass die Autos längs stehen: Die Ausrichtung ist falsch erfasst.

Die Pipeline kann das nicht wissen, denn auch ein zu schmal gezeichneter Umriss sähe so aus. Sie rechnet mit den
Angaben aus OSM und kommt auf **6 Stellplätze**. In den Hinweisen zu OSM-Daten steht dazu: „quer zur Straße nur 2,1 m
tief, ein quer geparktes Auto braucht dort mindestens 3,9 m“. Den Hinweis gibt es unter 80 % der nötigen Tiefe. Mit
`orientation=parallel` wären es (16,6 − 4,4) ÷ 5,2 = 2,3, also 3 Stellplätze.
[Way 1435947923](https://www.openstreetmap.org/way/1435947923)

### Kein Platz für ein Auto: Kapellenweg

![Parkfläche von 31,1 mal 1,3 m ohne Autos](parkflaechen/zu-schmal.svg)

Ein Auto ist 1,8 m breit. Umrisse werden meist vom Luftbild abgezeichnet und können um 0,4 m danebenliegen. Unter 1,4 m
passt also auch mit dieser Ungenauigkeit keines, egal wie lang die Fläche ist: **0 Stellplätze** und ein Hinweis zu
OSM-Daten. Ist eine Anzahl erfasst, gilt sie auch hier.
[Way 1434387246](https://www.openstreetmap.org/way/1434387246)

## Falsche Anzahl erfasst: Kiefholzstraße

![Parkfläche von 15,9 mal 4,7 m mit acht dicht nebeneinander stehenden Autos](parkflaechen/anzahl-weicht-ab.svg)

In OSM steht `capacity=8`, also zählen **8 Stellplätze**. Berechnet wären es (15,9 − 1,8) ÷ 2,5 = 5,6, also 6. Der
Unterschied von zwei Plätzen steht in den Hinweisen zu OSM-Daten: „capacity=8, berechnet wären es 6 (quer geparkt)“.

Im Luftbild ist Platz für sechs Autos: Die Berechnung stimmt, die Anzahl in OSM ist zu hoch. Die Pipeline kann das nicht
entscheiden, denn anderswo wird wirklich enger geparkt als üblich. Deshalb gilt die erfasste Anzahl, bis sie in OSM
berichtigt ist.
[Way 887655285](https://www.openstreetmap.org/way/887655285)

## Was nicht abgezogen wird

- **Stellen unter 0,5 m Länge:** So ungenau ist jeder Umriss.
- **Schmale Stellen über 10 m Länge:** Dann hat die Fläche zwei verschiedene Tiefen oder reicht um eine Ecke.
- **Der letzte Stellplatz:** Bliebe nach den Abzügen für kein Auto genug Länge, wird nichts abgezogen.
- **Bäume und Poller ohne Aussparung im Umriss:** Sie zählen nur, wenn sie mit `obstacle:parking=yes` erfasst sind.

Alle Grenzwerte stehen in [`parameters.toml`](../src/parkraum/parameters.toml), die Gründe in
[ADR 0038](adr/0038-form-der-parkflaechen.md).

Umrisse in den Zeichnungen: © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright), ODbL.
