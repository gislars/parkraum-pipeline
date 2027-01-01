# 0042: Straßenabschnitte enden nicht am Straßentyp

Status: angenommen, Dezember 2026. Ersetzt in [ADR 0037](0037-strassennetz.md), wo ein Straßenabschnitt endet.

## Kontext
Bisher endete ein Straßenabschnitt auch, wo Straßentyp oder Einbahnrichtung wechseln. Dadurch zerfiel zum Beispiel die
Ganghoferstraße in Berlin zwischen zwei Kreuzungen in zwei Abschnitte. Wer Stellplätze je Straße sucht, erwartet einen
Wert von Kreuzung zu Kreuzung. So teilt auch das Berliner Detailnetz die Straße ein.

Geteilt war eine Straße auch dort, wo sie nur auf sich selbst trifft: wo sie sich in zwei Fahrbahnen teilt, an
Wendestellen und an Mittelinseln. In Kurven blieben außerdem die beiden Fahrbahnen getrennt. In Berlin betraf das rund
6 % der Abschnitte (Januar 2027).

## Entscheidung
- **Ein Abschnitt endet** an einer Kreuzung, wo der Name wechselt oder eine Fußgängerzone beginnt. Dort gelten andere
  Regeln für das Parken, ein gemeinsamer Wert je 100 m wäre irreführend.
- **Keine Kreuzung** ist eine Stelle, an der nur Stücke derselben Straße zusammentreffen und sie auf genau einer anderen
  Seite weitergeht. Kurze Stücke ohne Namen im Inneren, meist Wendespuren, ändern daran nichts.
- **Ein breiter Mittelstreifen** zählt wie ein schmaler zum Inneren der Kreuzung: Stücke ohne Stellplätze unter
  `network_median_m`, die quer zwischen zwei Richtungsfahrbahnen derselben Straße liegen, sind keine Abschnitte, auch
  wenn es eine Querstraße mit eigenem Namen ist. Ausgenommen sind Kreisfahrbahnen, Querstraßen mit selbst zwei
  Fahrbahnen und Stücke, auf denen eine Straße nur Typ oder Richtung wechselt.
- **Kreuzung bleibt,** wo ein Arm gleichen Namens abzweigt, etwa eine Stichstraße.
- **Getrennt bleibt** eine ungeteilte Hauptfahrbahn, die neben Fahrbahnen gleichen Namens liegt. Zusammen zählte die
  Länge der Straße doppelt und der Wert je 100 m wäre zu niedrig.
- **Gegenfahrbahn** ist, was an der Mitte der kürzeren Fahrbahn links der längeren liegt. Vom Anfang zum Ende gemessen
  kippt die Seite schon in leichten Kurven.
- **Straßentyp und Einbahnrichtung trennen nur die Kanten des Netzes.** Dort braucht jede Kante genau einen Wert.
- **`highway` nennt den Typ mit der größten Länge,** `is_highway_mixed` den Wechsel. Das Fenster der Karte zeigt die
  Aufteilung.
- **Straßen ohne Namen** enden weiter auch an Straßentyp und Einbahnrichtung. Ohne Namen ist nicht sicher, dass beide
  Stücke dieselbe Straße sind.

## Folgen
- Unterschiedlich dichte Stücke bekommen einen gemeinsamen Wert je 100 m.
- Ein Abschnitt kann ungeteilte Stücke und zwei Fahrbahnen enthalten. `is_dual_carriageway` richtet sich nach dem
  längeren Teil, sonst zeichnete die Karte auch lange ungeteilte Stücke so schmal wie eine Fahrbahn.
- An Plätzen kann eine Ringhälfte als Gegenfahrbahn gelten, obwohl eine andere Straße hindurchführt. Die Länge
  zählt dann halb und der Wert je 100 m ist zu hoch, die Zahl der Stellplätze stimmt.
- Kreuzt eine Querstraße nur eine der beiden Fahrbahnen, endet der Abschnitt dort nicht.
- Zusammengefasste Abschnitte haben eine neue Kennung, ebenso manche Abschnitte, die an einer Kreuzung mit breitem
  Mittelstreifen enden. Stellplätze und Kennungen der Kanten bleiben gleich.
- Führt ein Abschnitt um einen solchen Mittelstreifen, kann er an derselben Kreuzung beginnen und enden.

## Verworfen
- **Mehrere Werte in `highway`:** Filter nach dem Straßentyp liefen dann ins Leere.
- **Jede Stelle ohne anders benannte Straße zusammenfassen:** Stichstraßen und Schleifen gleichen Namens gingen in der
  Hauptstraße auf.
- **`network_connector_m` für alle anheben:** Damit verschwänden auch normale kurze Straßen ohne Stellplätze.
- **Nur halbieren, was neben der Gegenfahrbahn liegt:** Plätze hätten die richtige Länge, dafür zählten Straßen doppelt,
  deren beide Seiten ein einziger Way abdeckt.
- **Fahrbahnen an vielen Stellen vergleichen:** findet kaum mehr Paare und verliert richtige an kurzen Blöcken.
