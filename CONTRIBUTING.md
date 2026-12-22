# Mitarbeiten

1. `make setup` einmal ausführen, optional `uv run pre-commit install -t pre-commit -t pre-push`.
2. Zuerst einen Test schreiben, der das gewünschte Verhalten beschreibt. Für fachliche Regeln baut
   [tests/integration/osm.py](tests/integration/osm.py) kleine Straßennetze in Metern.
3. Umsetzen, dann `make check`.
4. Pull Request mit kurzer Begründung öffnen. Grundsätzliche Weichenstellungen bekommen ein
   [ADR](docs/adr/README.md).

## Was die Prüfungen abdecken

| Bereich | Werkzeug |
|---|---|
| Python-Stil und Typen | ruff, mypy (strict) |
| SQL, Lua, Dockerfile | sqlfluff, luacheck, hadolint |
| Verhalten | pytest; Python-Abdeckung mindestens 90 % |
| Abhängigkeiten, Zugangsdaten | pip-audit, gitleaks |
| Ergebnisdaten | SQL-Prüfungen vor jedem Veröffentlichen |

Die Prozentzahl misst nur Python. SQL und Lua werden durch Tests ausgeführt, ihre Abdeckung wird
aber nicht gemessen. Neue Regeln dort brauchen deshalb immer einen eigenen Test.

## Laufzeit

Jeder Lauf speichert die Dauer je Stufe in `meta.run_stage`. Bei Änderungen am SQL vorher und
nachher mit demselben Ausschnitt messen:

```sql
select run_id, stage, round(seconds::numeric, 1) from meta.run_stage order by run_id, stage;
```

Richtwert: Nord-Neukölln (3 MB PBF, rund 3.000 Segmente) rechnet in etwa 3 Sekunden.
