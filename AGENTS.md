# Hinweise für Coding-Agenten

Gilt für opencode, Claude Code und andere. Menschen lesen [CONTRIBUTING.md](CONTRIBUTING.md).

## Orientierung
- `src/parkraum/lua/`: OSM-Tags auswerten. `parking.lua`, `conditions.lua` (Klassen der Parkregeln) und
  `obstacles.lua` sind reine Logik, `style.lua` nur Anbindung.
- `src/parkraum/sql/stages/`: Berechnung in nummerierten Stufen, laufen je Stapel
  Kacheln in temporären Tabellen. `000_input.sql` wählt die Rohdaten aus.
- `src/parkraum/sql/checks/`: liefert eine Abfrage Zeilen, wird nicht veröffentlicht.
- `src/parkraum/sql/publish.sql`: tauscht das Ergebnis der Kacheln in `core` aus.
- `src/parkraum/sql/changed_tiles.sql`: welche Kartenkacheln sich geändert haben (ADR 0023).
- `src/parkraum/sql/core.sql`: Ergebnistabellen, öffentliche Views `api`, alte Schnittstelle `processing`.
  Deren Namen, Spalten und Typen lesen fremde Anwendungen: nie ändern (ADR 0021).
- `web/`: Webserver, Startseite und Einstellungen für Kacheln und API. Limits je Besucher: `limits.conf` (ADR 0030).
- `web/site/background.mjs`: Hintergründe der Karte und Luftbild je Region. Neue Region dort bei ihrem Land ergänzen.
- `web/tileserv/`, `web/featureserv/`: Kacheldienst und API, selbst gebaut aus fremden Quellen (ADR 0031).
- `proxy/`: Vorlagen für nginx und fail2ban auf dem Server, davon startet nichts in Docker.
- `src/parkraum/sql/statistics.sql`: Kennzahlen je Gebiet, läuft beim Export und mit `parkraum statistics`.
- `src/parkraum/sql/queue/`: welche Kacheln neu berechnet werden müssen.
- `src/parkraum/parameters.toml`: alle fachlichen Zahlen.
- `src/parkraum/history.py` und `src/parkraum/sql/history*.sql`: Verlauf der Erfassung, ohne Einfluss auf das
  Ergebnis (ADR 0027). Die Vergangenheit in `meta.history` lässt sich nicht neu berechnen: nie leeren.
- `src/parkraum/health.py`: Überwachung mit ihren Schwellen, keine fachlichen Zahlen (ADR 0026).
- `src/parkraum/metrics.py`, `src/parkraum/system.py`, `web/metrics.js` und `monitoring/`: Messwerte, Alarme und
  Dashboards (ADR 0029).

## Regeln
- Fachliche Zahlen nie in SQL, Lua oder Python schreiben, sondern in `parameters.toml`.
- Stufen lesen Rohdaten nur über die `input_`-Tabellen, nie den ganzen Bestand.
- Wirkt eine Regel weiter als `context_m`, den Wert in `parameters.toml` erhöhen. Ausnahme sind Streifen
  über mehrere Ways, sie lädt `meta.strip_chain` ganz (ADR 0013). Schrittweise
  aktualisiert muss immer dasselbe herauskommen wie vollständig berechnet.
- IDs müssen bei gleichen Daten gleich bleiben: kein `row_number()` über alle Zeilen.
- Eine Änderung an `core.sql` leert beim nächsten Aufruf das Ergebnis und berechnet alles neu.
- Eine Änderung in `src/parkraum/lua/` verlangt einen neuen Import.
- Neue Ausstanzregel: ein `insert into cutout` mit eigenem `reason`, dazu ein Integrationstest.
- Jede Regeländerung beginnt mit einem Test aus OSM-Tags in `tests/integration/`.
- Spalten in `api` nur ergänzen. Umbenennen oder Entfernen braucht ein ADR.
- Abweichungen von der alten Pipeline in `docs/migration.md` eintragen.
- Nur größere Änderungen für Nutzer der Daten oder Befehle in `CHANGELOG.md` unter „Unveröffentlicht“ eintragen,
  kurz und knapp, im selben Commit. Kleines wie geänderte Texte weglassen. Ist ein neuer Import nötig, gehört das
  immer hinein.
- Bezeichner englisch, Kommentare und Dokumentation deutsch.
- Keine OSM-Daten, Exporte oder Zugangsdaten einchecken.

## Prüfen
- `make unit`: Sekunden, ohne Docker
- `make test`: alle Tests gegen eine Wegwerf-Datenbank
- `make check`: alle Prüfungen; muss vor jedem Commit grün sein
- Ändert sich nur Doku, genügen vor dem Commit statt `make check`:
  - `make unit`: Links, Befehle, Namen und Stufen in der Doku passen zum Code
  - `make test ARGS="-k test_data_model"`: `docs/datenmodell.md` nennt alle Views und Spalten in `api`
  - `make readme`, nur wenn sich das README ändert: Schritte unter „Loslegen“ funktionieren
- `make bench`: Rechenzeit je Stufe, nach Änderungen am SQL
- `make reference`: Sollwerte neu schreiben. Nur wenn die Änderung der Ergebnisse gewollt ist, nie um einen
  Test grün zu bekommen
