# Konzept: Was Parkraum ist und wie gerechnet wird

Für alle, die das Projekt kennenlernen oder seine Zahlen verwenden wollen. Vorwissen ist nicht nötig.

## Worum es geht

Wer Straßen neu aufteilen will, für Bäume, Radwege, Lieferzonen oder breitere Gehwege, muss wissen, wie viel Platz
heute dem Parken dient. Viele Städte haben dazu keine öffentlichen Zahlen. Parkraum berechnet sie aus
[OpenStreetMap](https://www.openstreetmap.org), einer freien Weltkarte, die Freiwillige pflegen.

Die Daten sind offen, und für jede Stadt gilt dieselbe Methode. Parkraum liefert die Zahlen, die Schlüsse ziehen
andere: Initiativen, Lokalpolitik, Presse, Verwaltung und Planung.

## So wird gerechnet

**Der Grundgedanke:** Wir messen, wo am Straßenrand geparkt werden darf, ziehen alles ab, was frei bleiben muss, und
zählen, wie viele Autos auf den Rest passen.

1. **Nachsehen, wo geparkt wird.** In OpenStreetMap steht für viele Straßenseiten, ob und wie dort geparkt wird: längs,
   schräg oder quer, auf der Fahrbahn, in einer Parkbucht oder auf dem Gehweg.
2. **Abziehen, was frei bleiben muss.** Dazu gehören Kreuzungen, Zufahrten, Zebrastreifen, Ampeln, Haltestellen und
   eingetragene Hindernisse.
3. **Autos zählen.** Ein längs geparktes Auto braucht mit Abstand 5,2 m Bordstein, ein quer geparktes 2,5 m. Es zählen nur
   ganze Autos. Steht in OpenStreetMap schon eine Anzahl, gilt diese.
4. **Regeln zuordnen.** Ist das Parken kostenlos, kostet es etwas, oder ist es Bewohnern vorbehalten?
5. **Zusammenzählen,** für jede Region, jeden Bezirk und jeden Stadtteil.

### Ein Beispiel

Eine Straßenseite ist 100 m lang, geparkt wird längs. Zwei Querstraßen, eine Zufahrt und ein Baum bleiben frei, zusammen
28 m.

![Straßenseite von 100 m: Rot bleibt frei, auf den drei blauen Abschnitten stehen 5, 5 und 3 Autos](../web/site/rechenbeispiel.svg)

Übrig bleiben drei Abschnitte mit zusammen 72 m. Darauf passen 5, 5 und 3 Autos, also **13 Stellplätze**. Ohne die Abzüge
wären es 19.

Alle Maße, Regeln und Sonderfälle stehen in der [Methodik](methodik.md).

## Was die Zahlen sagen und was nicht

- **Platz, nicht Auslastung.** Ob ein Stellplatz gerade frei ist, wissen wir nicht.
- **Meist berechnet.** Die Zahl folgt in der Regel aus der Länge des Parkstreifens, nicht aus einer Zählung vor Ort. Für
  ganze Stadtteile ist das aussagekräftig, für einen einzelnen Straßenabschnitt nur ein Richtwert.
- **Nur, was eingetragen ist.** Fehlen Angaben in OpenStreetMap, fehlen auch Stellplätze. Deshalb steht neben den Zahlen,
  welcher Anteil der Straßenseiten erfasst ist. Unter 75 % gilt ein Gebiet als nicht vergleichbar.
- **Straßenrand und Parkplätze getrennt.** Parkplätze und Garagen abseits der Straße sind gröber berechnet und oft privat.
  Sie werden nicht dazugezählt.

**So lässt sich eine Zahl zitieren:** „In Berlin gibt es am Straßenrand rund 1,15 Millionen Stellplätze. Erfasst sind 98 %
der Straßenseiten, die Zahl ist überwiegend berechnet. Quelle: Parkraum, © OpenStreetMap-Mitwirkende, ODbL, Stand
24.12.2026.“

## Regionen

Gerechnet wird in Regionen, meist Städten. Jede hat eine eigene Seite, die vier Fragen beantwortet:

- Wie viele Stellplätze gibt es am Straßenrand?
- Wie viel Platz brauchen sie?
- Wie viele liegen ganz oder halb auf dem Gehweg?
- Was kostet das Parken?

Wo die Grenzen in OpenStreetMap vorliegen, kommen Bezirke und Stadtteile im Vergleich dazu.

## Grundsätze

1. **Eine Quelle.** Alle Zahlen kommen aus OpenStreetMap. So sind sie nachprüfbar und überall gleich entstanden.
2. **Erfassung vor Ergebnis.** Wie vollständig die Daten sind, steht vor der Stellplatzzahl.
3. **Kein Vergleich ohne genug Daten.** Dann steht dort ein Strich statt einer Zahl.
4. **Nur das Nötige.** Jede Seite zeigt, was man dort braucht. Alles Weitere steht in den Dateien und in der API.

## Die Website

| Seite | Wofür |
|---|---|
| Startseite | verstehen, worum es geht |
| Regionen | die eigene Stadt finden |
| Seite der Region | Zahlen nachlesen und herunterladen |
| Karte | eine Straße oder ein Gebiet genauer ansehen |

## Wie es besser wird

Im Dezember 2026 ist von 20 Regionen nur Berlin gut genug erfasst. In den übrigen fehlen für mehr als 60 % der Straßenseiten
Angaben. Am meisten hilft deshalb, das Parken in
[OpenStreetMap einzutragen](https://wiki.openstreetmap.org/wiki/DE:Key:parking:both). Neue Angaben fließen mit der täglichen
Aktualisierung in die Zahlen ein.
