# Hinweise für Coding-Agenten

Gilt für opencode, Claude Code und andere. Menschen lesen [CONTRIBUTING.md](CONTRIBUTING.md).

## Orientierung
- `src/parkraum/lua/`: OSM-Tags auswerten. `parking.lua` ist reine Logik, `style.lua` nur Anbindung.
- `src/parkraum/sql/stages/`: Berechnung in nummerierten Stufen, laufen im Schema `build`.
- `src/parkraum/sql/checks/`: liefert eine Abfrage Zeilen, wird nicht veröffentlicht.
- `src/parkraum/sql/publish.sql`: öffentliche Views `api` und Übergangs-Views `legacy`.
- `src/parkraum/parameters.toml`: alle fachlichen Zahlen.

## Regeln
- Fachliche Zahlen nie in SQL, Lua oder Python schreiben, sondern in `parameters.toml`.
- Neue Ausstanzregel: ein `insert into cutout` mit eigenem `reason`, dazu ein Integrationstest.
- Jede Regeländerung beginnt mit einem Test aus OSM-Tags in `tests/integration/`.
- Spalten in `api` nur ergänzen. Umbenennen oder Entfernen braucht ein ADR.
- Abweichungen von der alten Pipeline in `docs/migration.md` eintragen.
- Bezeichner englisch, Kommentare und Dokumentation deutsch.
- Keine OSM-Daten, Exporte oder Zugangsdaten einchecken.

## Prüfen
- `make unit`: Sekunden, ohne Docker
- `make test`: alle Tests gegen eine Wegwerf-Datenbank
- `make check`: alles, was die CI prüft; muss vor jedem Commit grün sein
