# Hinweise für Coding-Agenten

Gilt für opencode, Claude Code und andere. Menschen lesen [CONTRIBUTING.md](CONTRIBUTING.md).

## Orientierung
- `src/parkraum/lua/`: OSM-Tags auswerten. `parking.lua`, `conditions.lua` (Klassen der Parkregeln),
  `obstacles.lua` und `entries.lua` (Einfahrten, die keine Straße sind) sind reine Logik, `style.lua` nur Anbindung.
- `src/parkraum/sql/stages/`: Berechnung in nummerierten Stufen, laufen je Stapel
  Kacheln in temporären Tabellen. `000_input.sql` wählt die Rohdaten aus.
- `src/parkraum/sql/checks/`: liefert eine Abfrage Zeilen, wird nicht veröffentlicht.
- `src/parkraum/sql/publish.sql`: tauscht das Ergebnis der Kacheln in `core` aus.
- `src/parkraum/sql/changed_tiles.sql`, `map_tiles.sql`: welche Kartenkacheln sich geändert haben (ADR 0023).
- `src/parkraum/sql/core.sql`: Ergebnistabellen, öffentliche Views `api`, alte Schnittstelle `processing`.
  Deren Namen, Spalten und Typen lesen fremde Anwendungen: nie ändern (ADR 0021).
- `web/`: Webserver, Startseite und Einstellungen für Kacheln und API. Limits je Besucher: `limits.conf` (ADR 0030).
- `web/site/background.mjs`: Hintergründe der Karte und Luftbild je Region. Neue Region dort bei ihrem Land ergänzen.
- `web/site/colors.mjs`: alle Farben der Karte und Diagramme, auch für die QGIS-Stile in `src/parkraum/qgis/`.
- `web/site/density.mjs`: Klassen der Ansicht „Stellplätze je Straße“, gleich in den QGIS-Stilen.
- `web/tileserv/`, `web/featureserv/`: Kacheldienst und API, selbst gebaut aus fremden Quellen (ADR 0031).
- `proxy/`: Vorlagen für nginx und fail2ban auf dem Server, davon startet nichts in Docker.
- `src/parkraum/sql/statistics.sql`: Kennzahlen je Gebiet, läuft beim Export und mit `parkraum statistics`.
- `src/parkraum/sql/network/`: Straßennetz mit Parkdaten je Region, läuft mit `parkraum network` (ADR 0037).
- `src/parkraum/sql/queue/`: welche Kacheln neu berechnet werden müssen.
- `src/parkraum/parameters.toml`: alle fachlichen Zahlen.
- `src/parkraum/history.py` und `src/parkraum/sql/history*.sql`: Verlauf der Erfassung, ohne Einfluss auf das
  Ergebnis (ADR 0027). Die Vergangenheit in `meta.history` lässt sich nicht neu berechnen: nie leeren.
- `src/parkraum/health.py`: Überwachung mit ihren Schwellen, keine fachlichen Zahlen (ADR 0026).
- `src/parkraum/metrics.py`, `src/parkraum/system.py`, `web/metrics.js` und `monitoring/`: Messwerte, Alarme und
  Dashboards (ADR 0029), Nutzung und Bots (ADR 0039). Neue Bots in `limits.conf` auch in `metrics.js` eintragen.
- `src/parkraum/sql/issue_*.sql`: Verlauf der Hinweise (ADR 0041), ohne Einfluss auf das Ergebnis. `meta.issue_change`
  lässt sich nicht neu berechnen: nie leeren. Neue Hinweisarten auch in `results.json` benennen.

## Regeln
- Fachliche Zahlen nie in SQL, Lua oder Python schreiben, sondern in `parameters.toml`.
- Stufen lesen Rohdaten nur über die `input_`-Tabellen, nie den ganzen Bestand.
- Wirkt eine Regel weiter als `context_m`, den Wert in `parameters.toml` erhöhen. Ausnahme sind Streifen
  über mehrere Ways, sie lädt `meta.strip_chain` ganz (ADR 0013). Schrittweise
  aktualisiert muss immer dasselbe herauskommen wie vollständig berechnet.
- `analyze` in den Stufen nur mit den Spalten der Verknüpfungen, Geometrien nur bei räumlicher Suche.
- IDs müssen bei gleichen Daten gleich bleiben: kein `row_number()` über alle Zeilen.
- Eine Änderung an `core.sql` leert beim nächsten Aufruf das Ergebnis und berechnet alles neu.
- Eine Änderung in `src/parkraum/lua/` verlangt einen neuen Import.
- Neue Ausstanzregel: ein `insert into cutout` mit eigenem `reason`, dazu ein Integrationstest.
- Jede Regeländerung beginnt mit einem Test aus OSM-Tags in `tests/integration/`.
- Spalten in `api` nur ergänzen. Umbenennen oder Entfernen braucht ein ADR, außer beim vorläufigen Straßennetz
  (`street_section`, `street_section_details`, `segment_side`).
- Abweichungen von der alten Pipeline in `docs/migration.md` eintragen.
- Nur größere Änderungen für Nutzer der Daten oder Befehle in `CHANGELOG.md` unter „Unveröffentlicht“ eintragen,
  kurz und knapp, im selben Commit. Kleines wie geänderte Texte weglassen. Ist ein neuer Import nötig, gehört das
  immer hinein. Ist keiner nötig oder wird nur neu berechnet, nicht erwähnen.
- Bezeichner englisch, Kommentare und Dokumentation deutsch.
- Keine OSM-Daten, Exporte oder Zugangsdaten einchecken.

## Prüfen
- **Harte Grenze: Lokal läuft kein Test und keine Prüfung länger als 20 Sekunden**, in der CI gilt sie nicht. Was
  länger braucht, wird vorher geteilt, parallel gestartet oder auf das Betroffene beschränkt. Eigene
  Aufrufe immer mit `timeout 20` starten, nach einem Abbruch nicht mit mehr Zeit wiederholen.
- **Alle lokalen Prüfungen einer Aufgabe zusammen dauern höchstens 30 Sekunden**, Fehlversuche zählen mit. Mehr nur, wenn
  vor dem Start mit Messwerten belegt ist, warum der lange Lauf dem Projekt nützt und welcher Schaden ohne ihn
  droht. „Sicherheitshalber“ ist keine Begründung.
- Vor dem Start prüfen, was den Lauf scheitern ließe: belegte Ports, eigene Testserver, fehlende Dateien.
- **Lokal nur, was Sekunden dauert. Alles andere prüft die CI, nie beides:**
  - Beim Entwickeln: nur der Test zur geänderten Stelle, `make test ARGS="-k name"`. Die Testdatenbank läuft danach
    weiter, `make down` beendet sie. Ganze Dateien mit eigenen Importen brauchen zusätzlich `-n 4`.
  - Vor dem Commit einmal: `make -j unit lint`. Was schon grün war, nicht wiederholen.
  - Ändern sich Rechenregeln (Lua, SQL-Stufen, `parameters.toml`), einmal `make test ARGS="-k test_neukoelln"`: Der
    Vergleich mit einem echten Stadtteil läuft nicht in der CI, weil dort die Daten fehlen.
- Nur in der CI: alle Tests, `make webtest`, `make security`. Nicht darauf warten, sondern weiterarbeiten. Schlägt
  etwas fehl, lokal nur diesen Test starten.
- `make check` und `make readme` überschreiten die Grenze: nur mit Begründung wie oben, `make readme` nur bei
  geänderten Schritten unter „Loslegen“.
- Nur Doku geändert: `make unit`, bei `docs/datenmodell.md` auch `make test ARGS="-k test_data_model"`.
- `make bench`: Rechenzeit je Stufe, nach Änderungen am SQL
- `make reference`: Sollwerte neu schreiben. Nur wenn die Änderung der Ergebnisse gewollt ist, nie um einen
  Test grün zu bekommen
