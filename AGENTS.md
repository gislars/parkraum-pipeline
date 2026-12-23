# Hinweise für Coding-Agenten

Gilt für opencode, Claude Code und andere. Menschen lesen [CONTRIBUTING.md](CONTRIBUTING.md).

## Orientierung
- `src/parkraum/lua/`: OSM-Tags auswerten. `parking.lua` ist reine Logik, `style.lua` nur Anbindung.
- `src/parkraum/sql/stages/`: Berechnung in nummerierten Stufen, laufen je Stapel
  Kacheln in temporären Tabellen. `000_input.sql` wählt die Rohdaten aus.
- `src/parkraum/sql/checks/`: liefert eine Abfrage Zeilen, wird nicht veröffentlicht.
- `src/parkraum/sql/publish.sql`: tauscht das Ergebnis der Kacheln in `core` aus.
- `src/parkraum/sql/core.sql`: Ergebnistabellen, öffentliche Views `api`, Übergangs-Views `legacy`.
- `src/parkraum/sql/queue/`: welche Kacheln neu berechnet werden müssen.
- `src/parkraum/parameters.toml`: alle fachlichen Zahlen.

## Regeln
- Fachliche Zahlen nie in SQL, Lua oder Python schreiben, sondern in `parameters.toml`.
- Stufen lesen Rohdaten nur über `input_road` und `input_area`, nie den ganzen Bestand.
- Wirkt eine Regel weiter als `context_m`, den Wert in `parameters.toml` erhöhen. Schrittweise
  aktualisiert muss immer dasselbe herauskommen wie vollständig berechnet.
- IDs müssen bei gleichen Daten gleich bleiben: kein `row_number()` über alle Zeilen.
- Eine Änderung an `core.sql` leert beim nächsten Aufruf das Ergebnis und berechnet alles neu.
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
