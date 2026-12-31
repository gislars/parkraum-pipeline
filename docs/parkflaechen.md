# Stellplätze auf eingezeichneten Parkflächen

Viele Parkbuchten sind in OpenStreetMap als eigene Fläche eingezeichnet. Diese Seite zeigt an echten Flächen aus
Berlin, wie daraus eine Zahl von Stellplätzen wird. Alle Maße und Zahlen stammen aus der Pipeline, Stand Dezember 2026.
Wie das Ergebnis insgesamt entsteht, steht in der [Methodik](methodik.md).

## Die Regeln in Kürze

1. **Ist eine Anzahl erfasst (`capacity`), gilt sie.** Ist sie nach der Länge der Fläche unrealistisch, gibt es einen
   Hinweis zu OSM-Daten. Fehlt sie, gilt die Schätzung eines Mappers (`est_capacity`).
2. **Sonst zählen Fläche und Tiefe.** Die Tiefe ist der Durchmesser des größten Kreises, der in die Fläche passt. Die
   Länge ist Fläche ÷ Tiefe.
3. **Länge durch Platz je Auto, gerundet,** ergibt die Stellplätze, mindestens einen.
4. **Teilt etwas die Fläche,** etwa eine Zufahrt, ein Hindernis oder ein Einschnitt, zählt jedes freie Stück für sich.
   Zusammen sind die Stücke höchstens so lang wie die Fläche.
5. **Unter 1,4 m Tiefe** wird kein Stellplatz berechnet.

| Aufstellung | Platz je Auto entlang der Straße | nötige Tiefe |
|---|---|---|
| längs | 5,6 m | 1,8 m |
| schräg | 2,45 m ÷ sin(Winkel), ohne erkennbaren Winkel 3,11 m (52°) | 3,56 m |
| quer | 2,45 m | 3,9 m |
| Behindertenparkplatz, nicht längs | 3,6 m | wie quer oder schräg |

Die Maße sind an Berliner Flächen mit erfasster Anzahl ermittelt ([ADR 0040](adr/0040-stellplaetze-der-parkflaechen.md)).
Quer und schräg hat eine Fläche unter 3,8 m Tiefe und 6,5 m Länge nur einen Platz. Flächen ab 8,8 m Tiefe haben mehrere
Reihen, dort gilt die Formel für Parkstreifen aus der [Methodik](methodik.md).

> Stellplätze = gerundet(Länge ÷ Platz je Auto)

Quer reichen 3,9 m Tiefe, weil ein Auto 0,5 m über den Bordstein ragen darf.

In den Zeichnungen ist die Parkfläche hellblau, die Straße grau und jedes Auto ein blaues Rechteck von 4,4 × 1,8 m. Alle
haben denselben Maßstab. Rot wird abgezogen. Oben und rechts stehen die Maße des Umrisses, unten die nutzbaren Stücke am
Bordstein. Der Pfeil zeigt die Fahrtrichtung auf dieser Straßenseite. Die Autos sind gleichmäßig verteilt, das zeigt
keine markierten Parklücken.

## Einfache Flächen

### Längs: Heidelberger Straße

![Parkfläche von 21,3 mal 2,0 m mit vier längs stehenden Autos](parkflaechen/laengs.svg)

Der größte Kreis in der Fläche misst 2,01 m. Fläche ÷ Tiefe ergibt 21,25 m, und 21,25 ÷ 5,6 = 3,8, gerundet
**4 Stellplätze**.

[Way 848079100](https://www.openstreetmap.org/way/848079100)

### Quer: Nossener Straße

![Parkfläche von 29,5 mal 4,1 m mit zwölf quer stehenden Autos](parkflaechen/quer.svg)

Fläche ÷ Tiefe ergibt 29,4 m, und 29,4 ÷ 2,45 = 12,0: **12 Stellplätze**. Die Fläche ist 4,1 m tief, ein Auto 4,4 m
lang. Das ändert nichts, denn es ragt etwas über den Bordstein.
[Way 600439442](https://www.openstreetmap.org/way/600439442)

### Schräg: Prinzregentenstraße

![Parallelogramm mit 31,7 m langer Kante an der Straße und elf schräg stehenden Autos](parkflaechen/schraeg.svg)

Die Fläche ist ein Parallelogramm. Ihre Enden stehen 59° zur Straße, so stehen auch die Autos. Bei verschiedenen Enden
gilt das, an dem man zuerst vorbeifährt. Je Auto sind das 2,45 ÷ sin(59°) = 2,85 m. Fläche ÷ Tiefe ergibt 31,3 m, und
31,3 ÷ 2,85 = 11,0: **11 Stellplätze**.
[Way 382365135](https://www.openstreetmap.org/way/382365135)

## Einschnitte: Herrfurthstraße

![Parkfläche von 48,5 m Länge mit zwei rot markierten Einschnitten, dazwischen drei, vier und vier Autos](parkflaechen/einschnitte.svg)

Ein Einschnitt ist eine Stelle, an der die Fläche weniger als 70 % ihrer üblichen Tiefe hat. Üblich sind hier 4,3 m,
die Grenze liegt also bei 3,0 m. An zwei Stellen ist die Fläche schmaler. Es bleiben drei Stücke:

Der Winkel am Anfang ist 46°, je Auto sind das 3,41 m. Fläche ÷ Tiefe ergibt 40,1 m, die drei Stücke am Bordstein sind
zusammen aber 43,8 m lang, weil die Fläche schräge Enden hat. Deshalb wird jedes Stück im selben Verhältnis gekürzt:

| Stück | gekürzt | ÷ 3,41 m | Stellplätze |
|---|---|---|---|
| 11,9 m | 10,9 m | 3,2 | 3 |
| 16,4 m | 15,0 m | 4,4 | 4 |
| 15,5 m | 14,2 m | 4,2 | 4 |
| **zusammen** | | | **11** |

Ohne die Einschnitte wären es 40,1 ÷ 3,41 = 11,8, also 12.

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
links 1,5 m und rechts 1,6 m vom Streifen abgezogen, dort stehen auf der Karte keine Autos. Für die Anzahl zählt die
Fläche, sie ist an den Enden ohnehin kleiner: Fläche ÷ Tiefe ergibt 25,3 m, und 25,3 ÷ 2,45 = 10,3, also
**10 Stellplätze**. Beim Längsparken gilt dieselbe Regel.
[Way 385315694](https://www.openstreetmap.org/way/385315694)

## Sehr schmale Flächen

### Falsche Ausrichtung erfasst: Fürstenwalder Allee

![Parkfläche von 16,6 mal 2,1 m, sieben quer stehende Autos ragen weit darüber hinaus](parkflaechen/sehr-schmal.svg)

In OSM steht `orientation=perpendicular`, also quer. Dafür braucht ein Auto 3,9 m Tiefe, die Fläche hat nur 2,1 m. Im
Luftbild ist zu sehen, dass die Autos längs stehen: Die Ausrichtung ist falsch erfasst.

Die Pipeline kann das nicht wissen, denn auch ein zu schmal gezeichneter Umriss sähe so aus. Sie rechnet mit den
Angaben aus OSM und kommt auf 16,55 ÷ 2,45 = 6,8, also **7 Stellplätze**. In den Hinweisen zu OSM-Daten steht dazu: „quer zur Straße nur 2,1 m
tief, ein quer geparktes Auto braucht dort mindestens 3,9 m“. Den Hinweis gibt es unter 80 % der nötigen Tiefe. Mit
`orientation=parallel` wären es 16,55 ÷ 5,6 = 3,0, also 3 Stellplätze.
[Way 1435947923](https://www.openstreetmap.org/way/1435947923)

### Kein Platz für ein Auto: Kapellenweg

![Parkfläche von 31,1 mal 1,3 m ohne Autos](parkflaechen/zu-schmal.svg)

Ein Auto ist 1,8 m breit. Umrisse werden meist vom Luftbild abgezeichnet und können um 0,4 m danebenliegen. Unter 1,4 m
passt also auch mit dieser Ungenauigkeit keines, egal wie lang die Fläche ist: **0 Stellplätze** und ein Hinweis zu
OSM-Daten. Ist eine Anzahl erfasst, gilt sie auch hier.
[Way 1434387246](https://www.openstreetmap.org/way/1434387246)

## Falsche Anzahl erfasst: Kiefholzstraße

![Parkfläche von 15,9 mal 4,7 m mit acht dicht nebeneinander stehenden Autos](parkflaechen/anzahl-weicht-ab.svg)

In OSM steht `capacity=8`, also zählen **8 Stellplätze**. Berechnet wären es 15,75 ÷ 2,45 = 6,4, also 6. Je
erfasstem Platz blieben nur 1,97 m, so eng wird quer nicht geparkt. Das steht in den Hinweisen zu OSM-Daten:
„capacity=8, berechnet wären es 6 (quer geparkt)“.

Im Luftbild ist Platz für sechs Autos: Die Berechnung stimmt, die Anzahl in OSM ist zu hoch. Bis sie dort berichtigt
ist, gilt sie trotzdem. Ein Unterschied allein wird nicht gemeldet, denn Plätze sind verschieden breit markiert: Der
Hinweis kommt ab zwei Plätzen Unterschied und nur, wenn je Platz quer unter 2,0 oder über 3,9 m bleiben, längs unter 4,6
oder über 9,0 m.
[Way 887655285](https://www.openstreetmap.org/way/887655285)

## Was nicht abgezogen wird

- **Stellen unter 0,5 m Länge:** So ungenau ist jeder Umriss.
- **Schmale Stellen über 10 m Länge:** Dann hat die Fläche zwei verschiedene Tiefen oder reicht um eine Ecke.
- **Der letzte Stellplatz:** Bliebe nach den Abzügen für kein Auto genug Länge, wird nichts abgezogen.
- **Bäume und Poller ohne Aussparung im Umriss:** Sie zählen nur, wenn sie mit `obstacle:parking=yes` erfasst sind.

Alle Grenzwerte stehen in [`parameters.toml`](../src/parkraum/parameters.toml), die Gründe in
[ADR 0038](adr/0038-form-der-parkflaechen.md) und [ADR 0040](adr/0040-stellplaetze-der-parkflaechen.md).

Umrisse in den Zeichnungen: © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright), ODbL.
