# 0007: Kreuzungen über Straßenflächen freihalten

Status: angenommen, Dezember 2026

## Kontext
Bisher wurden 5 m um die Schnittpunkte der Bordsteinlinien ausgestanzt. In breiten Einmündungen blieb
dazwischen ein Rest stehen, und Fortsetzungen derselben Straße mussten über den Namen erkannt werden.

## Entscheidung
Eine Kreuzung ist ein OSM-Knoten mit mindestens drei Armen. Freigehalten wird die Fläche jeder anderen
Straße in der Nähe des Knotens, erweitert um 5 m. Zufahrten nutzen dasselbe Verfahren ohne Zuschlag.

Ist die andere Straße kurz hinter dem Knoten in OSM geteilt, zählt das nächste Stück geradeaus mit. Sonst endet
die Fläche an der Teilung und erreicht den Bordstein der querenden Straße nicht. Erreichen mehrere
Straßen des Knotens dasselbe Stück, etwa den Bogen einer Wendeschleife, kreuzt es keine von ihnen.

Ebenso gilt der Abstand für den eigenen Parkstreifen hinter einer Teilung. Ist das Stück an der Kreuzung aber als
Parkverbot erfasst, beginnt das Parken dort, wo es endet: Wer das einzeichnet, hat es schon genauer erfasst, wie bei
Wendeplätzen ([ADR 0028](0028-radwege-und-wendeplaetze.md)). Ausgenommen sind Stücke, die noch auf der Fahrbahn der
anderen Straße enden. Sie sind aus einem anderen Grund geteilt.

Teilt sich eine Straße in zwei Richtungsfahrbahnen, treffen sich auch drei Arme. Diese Äste halten sich nicht
gegenseitig frei: Sie tragen denselben Namen, sind Einbahnstraßen in Gegenrichtung und führen geradeaus weiter. Quert
am selben Knoten eine andere Straße, gilt deren Abstand weiter. Manchmal sind beide Fahrbahnen ein einziger Way, der an der
Teilung wendet, etwa vor einer Kehre. Dann wird nur die ungeteilte Straße nicht freigehalten: Der Bordstein des
wendenden Ways führt um die Gabelung herum und kreuzt ihre Fahrbahn.

## Folgen
Keine Reste in Einmündungen und keine Sonderfälle für geteilte Ways. An T-Kreuzungen bleibt die
durchgehende Seite frei zum Parken. Straßen, die in OSM keinen gemeinsamen Knoten haben, gelten nicht
als Kreuzung. Schräge Einmündungen und Radwege ergänzt [ADR 0028](0028-radwege-und-wendeplaetze.md).
