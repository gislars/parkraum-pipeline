# Mitarbeiten

1. `make setup` einmal ausführen, optional `uv run pre-commit install -t pre-commit -t pre-push`.
2. Zuerst einen Test schreiben, der das gewünschte Verhalten beschreibt. Für fachliche Regeln baut
   [tests/integration/osm.py](tests/integration/osm.py) kleine Straßennetze in Metern.
3. Umsetzen und den betroffenen Test starten, vor dem Commit `make -j unit lint`. Alles andere prüft die CI. Ins [Changelog](CHANGELOG.md) kommen nur größere Änderungen für Nutzer,
   kurz und knapp, und immer, wenn ein neuer Import nötig ist. Kleines und interne Umbauten nicht.
4. Pull Request mit kurzer Begründung öffnen. Grundsätzliche Weichenstellungen bekommen ein
   [ADR](docs/adr/README.md).

## Was die Prüfungen abdecken

| Bereich | Werkzeug |
|---|---|
| Python-Stil, Komplexität und Typen | ruff, mypy (strict) |
| SQL, Lua, Dockerfile | sqlfluff, luacheck, hadolint |
| Verhalten | pytest; die Python-Abdeckung wird nur berichtet |
| Webserver, Kacheln, API, Limits | `make webtest` |
| Ergebnisse in einem echten Stadtteil | Sollwerte in `tests/reference/neukoelln.json` |
| Doku | Links, Spalten, Stufen, Befehle und Namen müssen zum Code passen |
| Anleitung | `make readme` führt die Schritte unter „Loslegen“ aus |
| Abhängigkeiten, Docker-Images, Workflows, Zugangsdaten | pip-audit, Trivy, zizmor, gitleaks |
| Ergebnisdaten | SQL-Prüfungen vor jedem Veröffentlichen |

Die Prozentzahl misst nur Python. Für SQL verlangt `tests/integration/test_rules.py` zu jeder
Prüfabfrage und jedem Ausstanzgrund einen Test. Andere neue Regeln in SQL und Lua brauchen ebenfalls
einen eigenen Test.

Referenztest, `make readme` und `make bench` brauchen `data/neukoelln.osm.pbf` mit OSM-Stand
2. August 2024. Die Datei ist nicht im Repository. Fehlt sie, wird der Referenztest übersprungen, auch in
der CI; die beiden anderen brechen ab.

## Tests bleiben schnell

Lokal soll keine Prüfung länger als 20 Sekunden dauern, `make unit`, `make lint` und `make test` mit `ARGS` brechen dann
ab. Alle Tests zusammen brauchen länger und laufen in der CI, dort gilt die Grenze nicht. Teuer
sind nicht die Tests, sondern jeder Import samt Berechnung. Darum teilen sich alle Tests, die nur `osm` und `run` benutzen, einen einzigen: Ihre Straßennetze liegen 2 km
auseinander in derselben Datei, und jeder Test sieht nur sein eigenes. Dafür gilt:

- Das Netz bleibt innerhalb von 1 km um den Nullpunkt, und `run()` wird genau einmal aufgerufen.
- Feste Koordinaten gehen von `osm.longitude` und `osm.latitude` aus.
- Wer mehr braucht, rechnet allein: automatisch durch weitere Fixtures wie `command` oder `conn`, sonst mit
  `@pytest.mark.own_import`. Das kostet jedes Mal mehrere Sekunden, also sparsam verwenden.
- Genügt eine einfache Straße mit eigener Datenbank, eine fertig gerechnete Vorlage aus
  [conftest.py](tests/integration/conftest.py) kopieren, statt neu zu importieren.
- Varianten derselben Regel kommen als mehrere Straßen in ein Netz, nicht als eigene Testfälle.

Einen einzelnen Test startet `make test ARGS="-k test_kerb_position"`.

## Ergebnisse ändern sich

Weicht das Ergebnis von den Sollwerten ab, nennt der Test jede geänderte Kennzahl. Ist das gewollt,
schreibt `make reference` die neuen Werte. Sie gehören in denselben Commit wie die Regel.

## Kacheldienst und API aktualisieren

Meldet `make security` eine Lücke in `web/tileserv` oder `web/featureserv`, genügt oft eine neuere Go-Version im
`Dockerfile`. Für eine Bibliothek schreiben diese Befehle neue Versionen nach `go.mod` und `go.sum`:

```bash
docker build --target build --tag dienst-build web/featureserv
docker run --rm -v "$PWD/web/featureserv:/out" dienst-build sh -c \
    'go get golang.org/x/text@latest && go mod tidy && cat go.mod > /out/go.mod && cat go.sum > /out/go.sum'
```

Nicht alles auf einmal mit `go get -u` erhöhen: ANTLR muss bleiben, wie es ist
([ADR 0031](docs/adr/0031-dienste-selbst-bauen.md)). Danach `make security` ausführen, `make webtest` prüft die Antworten.

## Version veröffentlichen

1. Im [Changelog](CHANGELOG.md) „Unveröffentlicht“ in Nummer und Datum umbenennen, zum Beispiel
   `0.1.0 – 2027-01-15`, und darüber einen neuen leeren Abschnitt „Unveröffentlicht“ anlegen.
2. Dieselbe Nummer in `pyproject.toml` eintragen und `uv lock` ausführen.
3. Den Commit mit `v` und der Nummer taggen.

Bis 1.0 erhöhen neue Regeln und geänderte Ergebnisse die mittlere Zahl, reine Korrekturen die letzte.

## Laufzeit

`make bench` rechnet Nord-Neukölln (3 MB PBF, rund 3.900 Segmente, etwa 2 Sekunden) mehrmals und
vergleicht jede Stufe mit den Richtwerten in `tests/reference/bench.json`. Es scheitert, wenn eine Stufe
deutlich mehr als 1,5-mal so lange braucht. Eine feste Vergleichsrechnung gleicht aus, wie schnell der
Rechner gerade ist. Unter Last bleibt das ungenau, deshalb gehört die Messung nicht zu `make check`.
Ist der Mehraufwand gewollt, neue Richtwerte schreiben:

```bash
make bench ARGS=tests/reference/bench.json
```

Die Dauer echter Läufe steht je Stufe in `meta.run_stage`.
