# Konzept

Dieses Dokument beschreibt, wozu es Parkraum gibt, wie die Zahlen entstehen und wie die Website aufgebaut ist.
Vorwissen ist nicht nötig.

## Ziel

Wenn eine Stadt Straßen umbauen will, etwa für Radwege, Bäume oder Lieferzonen, stellt sich schnell die Frage, wie
viele Parkplätze es dort gibt. Oft gibt es dazu keine öffentlichen Zahlen. Parkraum berechnet sie aus
[OpenStreetMap](https://www.openstreetmap.org), einer freien Weltkarte, die Freiwillige pflegen.

Alle Städte werden nach derselben Methode berechnet, und die Daten sind frei nutzbar. Das Projekt richtet sich an
Initiativen, Lokalpolitik und Presse, aber auch an Verwaltungen und Planungsbüros. Es bewertet die Zahlen nicht.

## Berechnung

1. In OpenStreetMap ist für viele Straßenseiten eingetragen, ob dort geparkt wird und wie die Autos stehen: längs,
   schräg oder quer, auf der Fahrbahn, in einer Parkbucht oder auf dem Gehweg.
2. Davon werden Stellen abgezogen, an denen nicht geparkt werden darf oder kein Platz ist, zum Beispiel Kreuzungen,
   Zufahrten, Zebrastreifen, Haltestellen und eingetragene Hindernisse.
3. Auf dem Rest wird gezählt, wie viele Autos hineinpassen. Für ein längs geparktes Auto werden 5,2 m Bordstein
   gerechnet, für ein quer geparktes 2,5 m. Ist in OpenStreetMap eine Anzahl eingetragen, wird sie übernommen.
4. Jeder Stellplatz bekommt die eingetragene Parkregel, zum Beispiel kostenlos, mit Parkschein oder nur für Bewohner.
5. Zum Schluss werden die Stellplätze je Region, Bezirk und Stadtteil zusammengezählt.

### Beispiel

An einer 100 m langen Straßenseite wird längs geparkt. Für zwei Querstraßen, eine Zufahrt und einen Baum gehen 28 m ab.

![Straßenseite von 100 m: Rot bleibt frei, auf den drei blauen Abschnitten stehen 5, 5 und 3 Autos](../web/site/rechenbeispiel.svg)

Die übrigen 72 m verteilen sich auf drei Abschnitte, auf die 5, 5 und 3 Autos passen. Das ergibt 13 Stellplätze. Ohne
die Abzüge wären es 19.

Alle Maße, Regeln und Sonderfälle beschreibt die [Methodik](methodik.md).

## Aussagekraft

Die Daten geben an, wie viele Autos am Straßenrand parken können. Ob ein Stellplatz gerade frei ist, geht daraus nicht
hervor.

Die meisten Zahlen sind aus der Länge der Parkstreifen berechnet. Für einen Stadtteil oder eine ganze Stadt ist das
genau genug, für einen einzelnen Straßenabschnitt nur ein Richtwert.

Wo in OpenStreetMap Angaben fehlen, fehlen auch Stellplätze. Deshalb steht bei jeder Region, welcher Anteil der
Straßenseiten erfasst ist. Sind es weniger als 75 %, zeigt die Website keine Vergleichswerte an.

Parkplätze und Garagen abseits der Straße werden getrennt ausgewiesen. Ihre Zahlen sind ungenauer, und viele sind
privat.

Zitieren lässt sich eine Zahl zum Beispiel so:

> In Berlin gibt es am Straßenrand rund 1,14 Millionen Stellplätze, überwiegend berechnet. Erfasst sind 98 % der
> Straßenseiten. Quelle: Parkraum, © OpenStreetMap-Mitwirkende, ODbL, Stand 24.12.2026.

## Regionen

Eine Region ist meist eine Stadt. Auf ihrer Seite stehen die Zahl der Stellplätze am Straßenrand, ihr Platzbedarf, der
Anteil auf dem Gehweg und die Parkgebühren. Sind Bezirke und Stadtteile in OpenStreetMap eingetragen, werden sie
einzeln aufgeführt.

Alle Zahlen kommen aus OpenStreetMap und lassen sich dort nachprüfen. Andere Quellen, etwa Einwohnerzahlen, werden nicht
verwendet.

## Website

| Seite | Inhalt |
|---|---|
| Startseite | Einführung und Berechnung |
| Regionen | alle Regionen mit Stellplätzen und Erfassung |
| Seite einer Region | Statistik und Downloads |
| Karte | Stellplätze einzelner Straßen und Gebiete |

Die Seiten zeigen nur die wichtigsten Zahlen. Alle weiteren stehen in den Dateien und in der API.

## Erfassung

Im Dezember 2026 gibt es 20 Regionen. Davon ist nur Berlin weitgehend erfasst, in den anderen fehlen Angaben für mehr
als 60 % der Straßenseiten. Wer [Parken in OpenStreetMap einträgt](https://wiki.openstreetmap.org/wiki/DE:Key:parking:both),
verbessert die Zahlen. Neue Einträge werden einmal am Tag übernommen.
