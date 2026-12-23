# 0004: Eine Zeile je Straßenseite, Parameter an einer Stelle

Status: angenommen, Dezember 2026. Die Rechenkoordinaten sind ersetzt durch [0010](0010-regionen.md).

## Kontext
Bisher gab es jedes Attribut doppelt (`parking_left_*`, `parking_right_*`). Beim Weiterreichen gingen
Spalten verloren. Fahrzeugmaße standen mehrfach und mit verschiedenen Werten im SQL.

## Entscheidung
Schon der Import schreibt eine Zeile je Straßenseite. Alle fachlichen Zahlen stehen in
`parameters.toml` und werden als Tabellen in jeden Lauf geladen. Die Rechenkoordinaten sind
EPSG:25833 in Metern.

## Folgen
Regeln gelten automatisch für beide Seiten. Parameter wirken ohne neuen Import, und jeder Lauf enthält
die verwendeten Werte. Im Westen Deutschlands sind Längen durch die Projektion um etwa 0,3 % zu groß.
