# 0028: Mehr Abstand an Radwegen und Wendeplätzen

Status: angenommen, Dezember 2026. Ergänzt [0007](0007-kreuzungen.md).

## Kontext
Der Vergleich mit dem [Methodenbericht](https://parkraum.osm-verkehrswende.org/project-prototype-neukoelln/report/) und
dem Skript der Parkraumkarte Neukölln zeigte drei Lücken:

- Seit 2020 ist Parken vor Kreuzungen auf 8 m statt 5 m verboten, wenn in Fahrtrichtung rechts neben der Fahrbahn ein
  Radweg baulich angelegt ist (StVO § 12 Absatz 3 Nummer 1). Auch der Methodenbericht rechnet das nicht.
- Wendekreise und Wendeschleifen blieben zum Parken frei. Das Skript hält dort 10 m und 15 m frei.
- Schräge Einmündungen sperrten auch die gegenüberliegende Seite, bei 45° etwa 4 m, bei 30° etwa 8 m.

## Entscheidung
- **Radweg:** `cycleway=track` oder `separate`, auch je Seite. `separate` heißt nur, dass der Radweg als eigene Linie
  erfasst ist; er gilt als baulich angelegt. Radfahrstreifen (`lane`) zählen nicht.
- **Nur vor der Kreuzung:** rechts in Zeichenrichtung der Straße, links entgegen. Hinter der Kreuzung bleiben 5 m. In
  Einbahnstraßen zählt nur die in Fahrtrichtung rechte Seite.
- **Wendeplätze:** `highway=turning_circle` und `turning_loop` mit eigenem Grund `turning`. Es zählt nur der Way, auf
  dem der Knoten liegt: Wer am Ende einen kurzen Way ohne Parken einzeichnet, hat es schon genauer erfasst.
- **Einmündungen:** Endet eine Straße an der Kreuzung, sperrt sie nur die Seite, auf der sie liegt.

## Folgen
In Berlin (Dezember 2026) entfallen von 1.154.069 Stellplätzen 1.299 an Wendeplätzen und 400 an Radwegen, zusammen
0,15 %. Die Korrektur an schrägen Einmündungen bringt in Nord-Neukölln einen Stellplatz.

Ein Radweg, der nur als eigene Linie ohne `cycleway` an der Straße erfasst ist, zählt nicht. Hinter `separate` kann
auch ein geschützter Radfahrstreifen stehen. Der Größe eines Wendeplatzes (`diameter`) folgt der Radius nicht.
