# 0041: Straßenabschnitte enden nicht am Straßentyp

Status: angenommen, Dezember 2026. Ersetzt in [ADR 0037](0037-strassennetz.md), wo ein Straßenabschnitt endet.

## Kontext
Bisher endete ein Straßenabschnitt auch, wo Straßentyp oder Einbahnrichtung wechseln. Dadurch zerfiel zum Beispiel die
Ganghoferstraße in Berlin zwischen zwei Kreuzungen in zwei Abschnitte. Wer Stellplätze je Straße sucht, erwartet einen
Wert von Kreuzung zu Kreuzung. So teilt auch das Berliner Detailnetz die Straße ein.

## Entscheidung
- **Ein Abschnitt endet** an einer Kreuzung, wo der Name wechselt oder eine Fußgängerzone beginnt. Dort gelten andere
  Regeln für das Parken, ein gemeinsamer Wert je 100 m wäre irreführend.
- **Straßentyp und Einbahnrichtung trennen nur die Kanten des Netzes.** Dort braucht jede Kante genau einen Wert.
- **`highway` nennt den Typ mit der größten Länge,** `is_highway_mixed` den Wechsel. Das Fenster der Karte zeigt die
  Aufteilung.
- **Straßen ohne Namen** enden weiter auch an Straßentyp und Einbahnrichtung. Ohne Namen ist nicht sicher, dass beide
  Stücke dieselbe Straße sind.

## Folgen
- Unterschiedlich dichte Stücke bekommen einen gemeinsamen Wert je 100 m.
- Zusammengefasste Abschnitte haben eine neue Kennung. Stellplätze und Kanten bleiben gleich.

## Verworfen
- **Mehrere Werte in `highway`:** Filter nach dem Straßentyp liefen dann ins Leere.
