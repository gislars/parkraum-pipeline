# 0008: OSM-Linie in der Mitte der freien Fahrgasse

Status: angenommen, Dezember 2026. Ersetzt [0005](0005-bordstein.md).

## Kontext
Wird links und rechts verschieden breit geparkt, ist offen, ob die OSM-Linie in der Mitte der ganzen
Fahrbahn oder der freien Fahrgasse liegt. Das OSM-Wiki spricht bei
[Highways](https://wiki.openstreetmap.org/wiki/Highways) von der Mitte der Hauptfahrstreifen ohne
Parkstreifen; `width` umfasst die Parkstreifen auf der Fahrbahn.

In Nord-Neukölln (OSM-Stand August 2024) sind viele Bordsteine als `barrier=kerb` erfasst. Gemessen
wurde ihr Abstand zur OSM-Linie, angegeben ist die mittlere Abweichung (Median) je Regel:

| Straßenseiten | Anzahl | Halbe Fahrbahn | Mitte der Fahrgasse | Alte Pipeline |
|---|---|---|---|---|
| beidseitig verschieden breites Parken | 199 | 1,24 m | **0,17 m** | 0,17 m |
| Parken nur auf einer Seite der Fahrbahn | 375 | 0,95 m | **0,76 m** | 1,08 m |
| Parkseite in einspurigen Einbahnstraßen | 172 | 0,84 m | **0,23 m** | 1,90 m |

## Entscheidung
Abstand des Bordsteins = halbe freie Fahrgasse + Parkstreifen dieser Seite auf der Fahrbahn. `lane`
zählt ganz, `half_on_kerb` halb, `on_kerb`, `street_side` und `shoulder` gar nicht. Das entspricht dem
ursprünglichen [street_parking.py](https://github.com/SupaplexOSM/street_parking.py).

Nicht übernommen werden zwei spätere Regeln der alten Pipeline: die Sonderregel „Parkstreifen + 0,5 m“
für Einbahnstraßen und die symmetrische Breite bei einseitigem Parken. Für beide fand sich in Issues,
Commits und OSM-Schema keine Begründung, und beide liegen weiter vom echten Bordstein entfernt.

Dasselbe gilt für separat erfasste Flächen: Steht an einer Seite `separate` und liegt dort eine Fläche auf der
Fahrbahn, belegt sie so viel Breite wie ein Parkstreifen ihrer Ausrichtung. Das gilt auch für Taxistände und
private Flächen und für den ganzen Way, selbst wenn die Fläche nur neben einem Teil liegt: Eine Straße hat nur einen
Abstand je Seite, und die Fahrgasse wird neben einer kurzen Fläche selten breiter.

**Ausnahme bei einseitigem Längsparken:** Wird nur auf einer Seite längs auf der Fahrbahn geparkt, liegt die OSM-Linie
in der Mitte der Fahrbahn. Nur in Einbahnstraßen mit erfasster `width` bleibt es bei der Mitte der Fahrgasse. Gemessen
wurde das im Dezember 2026 an 23.758 kartierten Bordsteinen in ganz Berlin:

| Einseitiges Parken | Seiten | Mitte der Fahrgasse | Halbe Fahrbahn |
|---|---|---|---|
| längs, Zweirichtungsverkehr, mit `width` | 2.009 | 1,08 m | **0,79 m** |
| längs, Einbahnstraße, mit `width` | 1.081 | **1,00 m** | 1,06 m |
| längs, Zweirichtungsverkehr, ohne `width` | 3.104 | 1,97 m | **1,79 m** |
| längs, Einbahnstraße, ohne `width` | 2.180 | 2,88 m | **2,84 m** |
| quer oder schräg, Zweirichtungsverkehr, ohne `width` | 157 | **1,15 m** | 1,54 m |

Angegeben ist die mittlere Abweichung (Durchschnitt). Die Verschiebung ließ den Bordstein außerdem an jeder Way-Grenze
springen, an der das Parken wechselt, etwa in der Regina-Jonas-Straße. In Wirklichkeit springt er dort im Median nur um
0,1 m. Zufahrten und Fußgängerzonen wurden nicht gemessen, für sie gilt die Ausnahme nicht.

## Folgen
Über alle 2.005 verglichenen Seiten sinkt die mittlere Abweichung auf 0,26 m (alte Pipeline 0,44 m).
Separate Flächen kamen später dazu und sind in
diesem Vergleich nicht enthalten. Einseitiges Parken bleibt am ungenauesten. `placement` wird noch nicht ausgewertet; dort weichen alle
Regeln um etwa 1 m ab.
