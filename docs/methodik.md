# Methodik

Dieser Bericht erklärt, wie aus OpenStreetMap-Daten Stellplätze werden, welche Annahmen darin stecken und wie
genau das Ergebnis ist. Er richtet sich an alle, die mit den Daten arbeiten. Programmierkenntnisse sind nicht nötig.

## Zusammenfassung

- Grundlage ist OpenStreetMap (OSM). Gezählt wird, was Freiwillige dort zum Parken eingetragen haben. Wo nichts
  eingetragen ist, fehlen auch Stellplätze im Ergebnis.
- Die Zahl der Stellplätze ist meist berechnet. Vom Parkstreifen werden alle Stellen abgezogen, an denen nicht geparkt
  werden kann. Auf dem Rest wird gezählt, wie viele Fahrzeuge hineinpassen.
- Ist in OSM eine Anzahl eingetragen, wird sie übernommen.
- Ob ein Stellplatz gerade frei ist, geht aus den Daten nicht hervor.
- Parkplätze abseits der Straße werden getrennt ausgewiesen. Die Zahlen am Straßenrand sind deutlich genauer.

## Überblick

```mermaid
flowchart TD
    A[1. Angaben aus OpenStreetMap lesen] --> B[2. Bordsteine bestimmen]
    B --> C[3. Parkstreifen anlegen]
    C --> D[4. Freizuhaltende Stellen abziehen]
    D --> E[5. Stellplätze zählen]
    E --> F[6. Parkregeln zuordnen]
    A --> G[7. Parkplätze und Garagen abseits der Straße]
    F --> H[8. Zahlen je Gebiet]
    G --> H
```

## Ein Beispiel

Eine Straßenseite ist zwischen den Mitten zweier Querstraßen 100 m lang. In OSM steht, dass hier längs auf der
Fahrbahn geparkt wird. Dazwischen liegen eine Grundstückszufahrt und ein Baum, der als Hindernis eingetragen ist.

![Straßenseite von 100 m: Rot bleibt frei, auf den drei blauen Abschnitten stehen 5, 5 und 3 Fahrzeuge](../web/site/rechenbeispiel.svg)

| Was abgezogen wird | Länge |
|---|---|
| zwei Querstraßen, 11 m breit: je halbe Breite (5,5 m) und 5 m Abstand | 21 m |
| Zufahrt | 4 m |
| Baum | 3 m |
| **Es bleiben** | **72 m** |

Die 72 m bestehen aus drei Abschnitten von 27,5 m, 26,5 m und 18 m. Darauf passen 5, 5 und 3 Fahrzeuge, zusammen
**13 Stellplätze**. Ohne die Abzüge wären es 19.

## Die Schritte im Einzelnen

### 1. Angaben aus OpenStreetMap lesen

Betrachtet werden Straßen von der Wohnstraße bis zur großen Hauptstraße, verkehrsberuhigte Bereiche und Fußgängerzonen.
Autobahnen und Schnellstraßen gehören nicht dazu. Zufahrts- und Betriebswege zählen nur, wenn dort Parken
eingetragen ist. Auf Baustellen wird kein Parken gezählt.

Für jede Straßenseite gibt es einen von fünf Zuständen:

| Zustand in den Daten | Bedeutung |
|---|---|
| `parking` | Parken ist eingetragen |
| `no_parking` | Parken ist verboten oder nicht möglich |
| `separate` | Die Parkfläche ist in OSM eigens eingezeichnet |
| `unknown` | Es ist nichts eingetragen: eine Datenlücke, kein Parkverbot |
| `not_expected` | Fußgängerzone ohne Angaben zum Parken, dort sind auch keine zu erwarten |

Fehlt an einer Straßenseite die Angabe, wie die Fahrzeuge stehen, wird auf der Fahrbahn und in Parkbuchten längs
angenommen. Beim Parken auf dem Gehweg wird nichts angenommen. Solche Streifen haben dann keine Stellplatzzahl,
außer sie ist in OSM eingetragen.

### 2. Bordsteine bestimmen

In OSM ist eine Straße nur eine Linie. Wo der Bordstein liegt, ergibt sich aus der Fahrbahnbreite. Ist sie nicht
eingetragen, gilt ein typischer Wert:

| Straße | Angenommene Fahrbahnbreite |
|---|---|
| Hauptstraße und Verbindungsstraße (`primary`, `secondary`, `tertiary`) | 11 m |
| Wohnstraße und alle übrigen | 8 m |
| Fußgängerzone | 5 m |
| Zufahrts- und Betriebsweg | 4 m |
| Grundstückszufahrt | 2,5 m |

Die Linie gilt als Mitte der freien Fahrgasse. Wird nur auf einer Seite auf der Fahrbahn geparkt, liegt der Bordstein
dort also weiter von der Linie entfernt. Beim Längsparken gilt das nur in Einbahnstraßen
mit eingetragener Breite. Eigens eingezeichnete Parkflächen auf der Fahrbahn zählen dabei mit. Im Test mit 2.005 Straßenseiten in Nord-Neukölln lag der berechnete Bordstein im Mittel (Median) 0,26 m
neben dem kartierten.

Teilt sich eine Straße in zwei Richtungsfahrbahnen, knickt die Linie zur Seite. Der äußere Bordstein läuft dort
trotzdem gerade weiter, solange sich die Straße nicht wirklich weitet.

### 3. Parkstreifen anlegen

Wo Parken eingetragen ist, läuft am Bordstein ein Parkstreifen entlang. Drei Fälle werden unterschieden:

- **Parken als Eigenschaft der Straße:** Der Streifen reicht zunächst über die ganze Straßenseite.
- **Eingezeichnete Parkfläche an der Straße,** zum Beispiel eine Parkbucht: Sie wird auf den nächsten Bordstein
  der Fahrbahn neben ihr übertragen, wenn er höchstens 10 m entfernt ist. Hat die Straße dort `parking=separate` und
  verläuft kein anderer Weg näher, sind es bis zu 20 m. Sind zwei Straßen fast gleich nah, entscheiden `street:name`
  der Fläche und `parking=separate` an der Straße. Führt die nächste quer durch sie hindurch, zählt die Straße an ihrer
  langen Seite. Ihre Länge am Bordstein bestimmt die Zahl der Stellplätze. Ist sie
  gerade eingezeichnet, behält der Streifen ihre Richtung, auch wenn die Straßenlinie daneben abknickt. Beim
  Schrägparken zählt die Kante an der Straße, wenn die Fläche vier Ecken und zwei etwa gleich lange Längskanten hat.
  Liegt weniger als 60 % einer geraden Fläche am Bordstein, etwa weil sie quer zur Straße liegt oder über deren Ende
  hinausreicht, zählt ihre eigene Länge. Dasselbe gilt, wenn die Straße um sie herum abbiegt.
- **Einzelner Stellplatz als Punkt,** oft ein Behindertenparkplatz: Er bekommt die Länge, die seine Fahrzeuge
  brauchen. Der Bordstein darf höchstens 6 m entfernt sein.

Liegen ein Streifen und eine eingezeichnete Fläche an derselben Stelle, zählt nur die Fläche. Liegen
Parkflächen übereinander, zählen die einzelnen Teile statt der ganzen, von zwei gleichen die jüngere
([ADR 0009](adr/0009-parkflaechen.md)). So wird nichts doppelt gezählt. Taxistände und eingezeichnete Parkflächen, die privat sind, zählen nicht als Stellplätze.

### 4. Freizuhaltende Stellen abziehen

Aus den Streifen wird alles herausgeschnitten, wo nicht geparkt werden darf oder kein Platz ist:

| Stelle | Was frei bleibt |
|---|---|
| Kreuzung, Einmündung | Breite der anderen Straße und 5 m Abstand auf jeder Seite, vor der Kreuzung 8 m, wenn rechts der Fahrbahn ein Radweg angelegt ist. Gegenüber einer Einmündung darf geparkt werden. Teilt sich eine Straße in zwei Richtungsfahrbahnen, ist das keine Kreuzung |
| Wendekreis, Wendeschleife | 10 m und 15 m um die Mitte |
| Zufahrt, auch Feldwege, Feuerwehrzufahrten und Gehwege mit Freigabe für Kfz | Breite der Zufahrt, mindestens 4 m |
| Zebrastreifen, Fußgängerampel | je 4,5 m nach beiden Seiten |
| Ampel an der Haltelinie | je 10 m nach beiden Seiten, nur auf der Straßenseite der betroffenen Fahrtrichtung |
| Querung mit vorgezogenem Gehweg oder Sperrfläche | je 3 m nach beiden Seiten |
| markierte Querung | je 2 m nach beiden Seiten |
| andere Querung | je 2,5 m nach beiden Seiten |
| Haltestelle | je 15 m nach beiden Seiten, nur auf der Straßenseite der Haltestelle |
| Hindernis | je nach Art, zum Beispiel Baum 3 m, Laterne 0,8 m, Glascontainer 10 m, Fahrradbügel je 1,6 m |

Dabei gilt:

- **Hindernisse zählen in der Regel nur mit einem eigenen Vermerk in OSM,** dass sie das Parken behindern
  (`obstacle:parking=yes`). Ein Straßenbaum ohne diesen Vermerk verringert die Zahl nicht.
- **Ohne Vermerk zählen** nur Laderampen, Parklets, Sperrflächen sowie Mobilitätsstationen und Abstellanlagen für
  Zweiräder und E-Scooter, die laut OSM im Parkstreifen liegen. Bei ihnen ist auch so klar, dass sie Parkraum belegen.
- **Poller zählen nur mit Vermerk.** Sperren sie eine Abstellfläche ab, wird die erfasste Fläche abgezogen, nicht der
  einzelne Poller.
- **Eingezeichnete Parkflächen** gelten so, wie sie gezeichnet sind. Abgezogen werden nur Zufahrten und Querungen, die
  hindurchführen, Hindernisse, die darin liegen, und Stellen, an denen die Fläche selbst zu schmal ist: Einschnitte und
  spitze Enden. [Beispiele mit Zeichnungen](parkflaechen.md). Liegen sie nicht an einer Straße, zählen sie an der
  nächsten Zufahrt.
- **Haltestellen** sperren ganztägig, auch wenn dort nur zeitweise ein Bus fährt. In Parkbuchten und auf
  eingezeichneten Parkflächen wird für sie nichts abgezogen: Dort zeigt schon die Bucht, wo geparkt werden kann.
- **Reststücke** unter 1,7 m entfallen.

Welche Stellen herausgeschnitten wurden und warum, zeigen die Karte und der Datensatz `api.cutout`.

### 5. Stellplätze zählen

**Steht eine Anzahl in OSM, wird sie übernommen.** Sie gilt für die ganze Straßenseite oder Fläche und wird nach Länge
auf die verbliebenen Abschnitte verteilt. Abzüge verringern sie nicht. In der Spalte `capacity_source` steht dann `tag`.
Hat eine eingezeichnete Parkfläche an der Straße keine Anzahl, aber die Schätzung eines Mappers (`est_capacity`), gilt
diese, gekennzeichnet mit `tag_estimated`.

**Sonst wird aus der Länge gerechnet** (`estimated`). Für Parkstreifen an der Straßenlinie gelten diese Maße entlang des
Bordsteins:

| Aufstellung | Platz für ein Fahrzeug | Abstand von Fahrzeug zu Fahrzeug |
|---|---|---|
| längs | 4,4 m | 5,2 m |
| schräg (54°) | 4,04 m | 3,1 m |
| quer | 1,8 m | 2,5 m |

Das erste Fahrzeug braucht nur seinen eigenen Platz, jedes weitere den ganzen Abstand. Es zählen nur ganze Fahrzeuge,
gerundet wird immer ab:

> Stellplätze = abgerundet((Länge − Platz für ein Fahrzeug) ÷ Abstand) + 1

Auf 9 m passt längs also ein Fahrzeug, denn zwei brauchen 9,6 m.

Besonderheiten:

- **Geteilte Straßen:** In OSM besteht eine Straße oft aus mehreren Stücken. Läuft derselbe Parkstreifen weiter, wird er
  gemeinsam gezählt, damit an der Grenze kein Stellplatz verloren geht.
- **Versetztes Parken:** In manchen schmalen Straßen ist Parken auf beiden Seiten erlaubt, aber nicht nebeneinander. Ist
  das in OSM eingetragen, zählt jede Seite nur zur Hälfte, auch bei einer eingetragenen Anzahl.
- **Eingezeichnete Parkflächen** rechnen anders: Fläche ÷ Tiefe ergibt die Länge, geteilt durch 5,6 m (längs), 2,45 m
  (quer) oder 2,45 m ÷ sin(Winkel) (schräg), gerundet. Der Winkel folgt den Enden der Fläche. Mindestens ein Stellplatz
  bleibt, außer die Fläche ist weniger als 1,4 m tief ([Beispiele mit Bildern](parkflaechen.md),
  [ADR 0040](adr/0040-stellplaetze-der-parkflaechen.md)).
- **Fehlt die Ausrichtung einer Parkfläche,** zählt sie längs, wenn sie weniger als 3,5 m tief ist. Sonst gilt die Angabe
  an der Straße, ohne sie Querparken. Ausnahmen nennt [ADR 0043](adr/0043-fehlende-ausrichtung.md). Eine eingetragene
  Ausrichtung gilt immer, auch wenn sie nicht zur Tiefe passt. Beides steht in den Hinweisen zu OSM-Daten.
- **Weicht die eingetragene Anzahl** einer Parkfläche von der berechneten ab, gilt trotzdem die eingetragene. In den
  Hinweisen zu OSM-Daten steht das nur, wenn so eng oder so weit niemand parkt.
- **Behindertenparkplätze als Punkt** sind längs 7 m lang, quer 3,5 m und schräg am Bordstein 4,33 m breit.

Jeder gezählte Stellplatz am Straßenrand bekommt einen Punkt auf der Karte. Er zeigt eine rechnerische Verteilung, keine
markierte Parklücke.

### 6. Parkregeln zuordnen

Die Regeln aus OSM werden zu einfachen Klassen zusammengefasst:

- **Bewirtschaftung** (`management`): kostenfrei, gebührenpflichtig, nur für Bewohner, gemischt oder unbekannt.
- **Einschränkungen** (`restrictions`): zum Beispiel Ladezone, Behindertenparkplatz, Carsharing oder Höchstparkdauer.
  Gelten sie nur zu bestimmten Zeiten, stehen sie getrennt in `restrictions_temporary`.
- **Zugang** (`access_type`): öffentlich, Kunden, Bewohner, Mitarbeitende, Gewerbe, privat oder Sonstiges.

Zwei Dinge sind beim Auswerten wichtig:

- **Eingeschränkte Stellplätze zählen mit.** Eine Ladezone oder ein Halteverbot von 8 bis 18 Uhr verringert die Zahl
  nicht. Nur Straßenseiten mit dauerhaftem Park- oder Halteverbot fallen ganz weg.
- **Fehlende Angaben bleiben sichtbar.** Ist keine Gebühr eingetragen, heißt es „unbekannt“ und nicht „kostenfrei“. Beim
  Zugang gilt Parken am Straßenrand ohne Angabe als öffentlich, außer der Betreiber ist als privat eingetragen.

Alle Werte erklärt das [Datenmodell](datenmodell.md#apisegment).

### 7. Parkplätze und Garagen abseits der Straße

Parkplätze, Parkhäuser, Tiefgaragen, Garagen und Carports stehen in einem eigenen Datensatz. Die Zahl der Stellplätze
stammt aus der ersten Quelle, die vorhanden ist:

1. aus der in OSM eingetragenen Anzahl (`tag`),
2. aus einzeln eingezeichneten Stellplätzen, wenn sie mindestens 30 % des Parkplatzes bedecken (`spaces`),
3. aus der Grundfläche (`estimated`).

Für die Berechnung wird die Fläche durch den Platzbedarf je Stellplatz geteilt. Fahrwege sind darin enthalten:

| Art | Fläche je Stellplatz |
|---|---|
| Parkplatz bis 200 m² | 14,8 m² |
| Parkplatz bis 500 m² | 23,6 m² |
| größerer Parkplatz, Parkdach | 28 m² |
| Parkhaus | 28,2 m² je Etage |
| Tiefgarage | 31,3 m², gerechnet mit einer Etage |
| Garage | 16,8 m² |
| Carport | 14,9 m² |

Doppelt Eingetragenes zählt nur einmal. Parkstreifen, die auf einem Parkplatz liegen, werden von dessen berechneter Zahl
abgezogen. Ein Carport über einer Parkfläche an der Straße zählt nur dort. Ist von einer Tiefgarage nur die Einfahrt
eingetragen, fehlt sie in der Summe.

### 8. Zahlen je Gebiet

Für Regionen und Verwaltungsgebiete wie Bezirke werden die Ergebnisse zusammengezählt. Ein Stellplatz am Straßenrand
zählt dort, wo sein Punkt liegt. Streifen und Bordsteine zählen dort, wo ihre Mitte liegt. Gebiete überlappen sich, zum
Beispiel Bezirk und Ortsteil. Deshalb nur Gebiete derselben Ebene addieren.

Neben jeder Zahl steht, für welchen Anteil der Straßenseiten Angaben zum Parken vorliegen (`coverage_percent`).
Fußgängerzonen ohne Angaben bleiben dabei außen vor.

Vor jeder Veröffentlichung wird automatisch geprüft, ob die Zahl der Punkte zu den Stellplätzen passt, ob kein
Parkstreifen in eine freizuhaltende Stelle ragt und ob eingetragene Zahlen unverändert geblieben sind.

Wie sich die Erfassung seit 2021 entwickelt hat, zeigt die Seite jeder Region, für die die OSM-Historie eingelesen ist.
Dort zählt auch das frühere Schema `parking:lane`, das die übrigen Zahlen nicht auswerten
([ADR 0027](adr/0027-verlauf.md)).

### 9. Straßen von Kreuzung zu Kreuzung

Für Fragen wie „Wie viele Stellplätze hat diese Straße zwischen zwei Kreuzungen?“ gibt es die Ergebnisse auch je
Straßenabschnitt und Straßenseite: auf der Karte als „Stellplätze je Straße“ und in den Downloads als
`street_network_<Region>.gpkg`. Zwei Richtungsfahrbahnen derselben Straße zählen als ein Abschnitt. Ein Abschnitt endet
auch, wo der Name wechselt oder eine Fußgängerzone beginnt. Wechselt nur der Straßentyp, etwa zum verkehrsberuhigten
Bereich, geht er weiter, und das Fenster der Karte zeigt Länge und Stellplätze je Typ. Ebenso, wo sich die Straße nur in
zwei Fahrbahnen teilt oder eine Wendestelle hat. Kurze Stücke ohne Stellplätze, die nur den Mittelstreifen queren,
gehören zur Kreuzung ([ADR 0042](adr/0042-strassenabschnitte.md)).

- **Nicht enthalten** sind Zufahrten samt ihren Stellplätzen sowie Autobahnen und Schnellstraßen. Wie viele Stellplätze
  fehlen, nennt die `README.txt` der Region.
- **Kurze Abschnitte** haben schnell hohe Werte je 100 m. Zum Vergleichen besser `capacity` und `length_m` zusammenzählen
  und dann teilen.
- **Zweck:** eine erste Grundlage für die Planung. Für Anordnungen oder Entwürfe reichen die Daten nicht, dafür ist eine
  Aufnahme vor Ort nötig.

## Wie genau sind die Zahlen?

Am zuverlässigsten sind Summen für größere Gebiete mit hoher Erfassung. Für einen einzelnen Straßenabschnitt ist die
Zahl ein Richtwert.

### Vergleich mit gezählten Stellplätzen

Das Parkraumprojekt hat berechnete Stellplätze am Straßenrand zweimal mit Zählungen verglichen:

| Untersuchung | Gezählt | Abweichung der Berechnung |
|---|---|---|
| [Neukölln](https://parkraum.osm-verkehrswende.org/project-prototype-neukoelln/report), sehr genau erfasst | über 70 Straßenabschnitte, vor Ort | insgesamt unter 1 %; längs 1,1 % zu hoch, schräg und quer 8 bis 9 % zu niedrig |
| [Friedrichshain-Kreuzberg 2022](https://parkraum.osm-verkehrswende.org/posts/2022-09-09-stichprobenpruefung), grob erfasst | 30 zufällig gewählte Straßen mit 1.497 Stellplätzen, auf Straßenfotos | 18 % zu hoch |
| dieselben 30 Straßen, danach genau erfasst | wie oben | unter 1 % |

Beide Vergleiche gelten für frühere Fassungen der Berechnung nach demselben Grundsatz.

### Vergleich mit Angaben aus OSM

| Geprüft | Ergebnis |
|---|---|
| Eingezeichnete Parkflächen an der Straße, Berlin, 3.048 Flächen | berechnete Zahl stimmt in 88 % der Fälle genau mit der eingetragenen überein |
| davon 278 Schrägparkflächen | in 65 % der Fälle genau gleich |
| Parkplätze abseits der Straße, Berlin | Summe der berechneten Zahlen weicht etwa 5 % von den eingetragenen Zahlen ab |
| Garagen, Berlin | berechnete Zahl 3 % zu niedrig |
| Parkhäuser, Berlin | berechnete Zahl 13 % zu niedrig |
| Tiefgaragen, Berlin | berechnete Zahl 25 % zu niedrig, nur 19 Vergleichsfälle |

In Berlin liegen im Dezember 2026 für 98 % der Straßenseiten Angaben zum Parken vor. Abseits der Straße
sind 85 % der Stellplätze berechnet und nur 15 % öffentlich zugänglich.

### Was die Zahl zu hoch oder zu niedrig macht

| Eher zu niedrig | Eher zu hoch |
|---|---|
| Parken ist in OSM nicht eingetragen | Bäume, Poller oder andere Hindernisse sind nicht als Hindernis eingetragen |
| Die Aufstellung beim Gehwegparken fehlt, der Streifen hat keine Zahl | Zufahrten oder Querungen fehlen in OSM |
| Kleine Autos stehen enger als angenommen | Große Fahrzeuge oder größere Lücken brauchen mehr Platz als angenommen |
| Haltestellen sperren auch außerhalb der Betriebszeit | Versetztes Parken in schmalen Straßen ist nicht eingetragen |

Auch OSM selbst kann veraltet oder falsch sein. Weicht die wirkliche Fahrbahn vom angenommenen Wert ab, liegt der
Bordstein etwas daneben, und an Einmündungen ändert sich die freigehaltene Länge.

## Hinweise zum Verwenden

- Eine Stellplatzzahl nur zusammen mit `coverage_percent` weitergeben. Wo wenig erfasst ist, ist auch die Zahl klein.
- `api.parking_area` zeigt nur die Form von Parkflächen. Ihre Stellplätze stecken schon in `api.segment` und dürfen nicht
  noch einmal gezählt werden.
- Stellplätze am Straßenrand und auf Parkplätzen getrennt nennen. Die Zahlen aus `api.parking_lot` sind meist berechnet
  und oft privat. Vor dem Summieren nach `capacity_source` und `access_type` filtern.
- Wer nur Stellplätze ohne Einschränkung sucht, filtert nach leeren `restrictions` und, je nach Frage,
  `restrictions_temporary`.
- OSM ändert sich laufend, deshalb den Datenstand nennen. Er steht in jeder exportierten Datei oder in der beiliegenden
  `QUELLE.txt`.
- Als Quelle „© OpenStreetMap-Mitwirkende, ODbL“ angeben.

Fehler lassen sich am besten direkt in [OpenStreetMap](https://www.openstreetmap.org) beheben, sie verschwinden dann mit der
nächsten Aktualisierung. Auffällige Einträge sammelt `api.tag_issue`,
die Karte zeigt sie in der Ebene „Hinweise zu OSM-Daten“. Zum Abarbeiten gibt es dort zwei Wege, jeweils für das
gewählte Gebiet, die eigene Fläche oder den Ausschnitt und auf Wunsch nur für eine Art:

- **In JOSM laden** öffnet die betroffenen Objekte in einer eigenen Ebene, ohne ihre Umgebung. Dafür muss JOSM laufen
  und die Fernsteuerung in seinen Einstellungen aktiviert sein.
- **Als GPX laden** liefert je Hinweis einen Wegpunkt mit Befund und Prüffrage, für JOSM und für Karten-Apps unterwegs.

Einen einzelnen Hinweis öffnen die Links an seinem Punkt in iD oder mit Umgebung in JOSM. Hinweise können falsch sein:
nur ändern, was vor Ort, im Luftbild oder auf aktuellen Straßenfotos zu erkennen ist. Zu Fotos der Stelle führen die
Links zu Mapillary und Panoramax, nicht überall gibt es welche.

## Begriffe

| Begriff | Bedeutung |
|---|---|
| OpenStreetMap (OSM) | freie Weltkarte, die Freiwillige pflegen |
| Parkstreifen | Bereich am Bordstein, in dem geparkt wird |
| Segment (`api.segment`) | zusammenhängendes Stück Parkstreifen nach allen Abzügen |
| Kapazität (`capacity`) | Zahl der Stellplätze, nicht der freien Plätze |
| Erfassung (`coverage_percent`) | Anteil der Straßenseiten mit Angaben zum Parken |

## Mehr dazu

- [Datenmodell](datenmodell.md): alle Datensätze und Spalten
- [Entscheidungen](adr/README.md): Begründung, Quellen und Messungen zu den einzelnen Regeln
- [parameters.toml](../src/parkraum/parameters.toml): alle Annahmen als Zahlen. Weicht dieser Bericht davon ab, gilt diese
  Datei
