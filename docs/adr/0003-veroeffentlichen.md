# 0003: Bauen, prüfen, dann veröffentlichen

Status: ersetzt durch [0010](0010-regionen.md): Geprüft und veröffentlicht wird jetzt je Stapel Kacheln.

## Kontext
Die alte Pipeline überschrieb Tabellen direkt und lief nach SQL-Fehlern weiter. Nutzer konnten halbe
oder leere Ergebnisse sehen.

## Entscheidung
Gerechnet wird im Schema `build`. Nach bestandenen Prüfungen ersetzt eine einzige Transaktion das
Schema `core` und die öffentlichen Views.

## Folgen
Leser sehen immer einen vollständigen Stand. Während eines Laufs wird etwa der doppelte Platz
gebraucht. Eigene Views auf `core` gehen beim Tausch verloren, deshalb nur `api` verwenden.
