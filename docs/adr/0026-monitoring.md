# 0026: Ein Prüfdienst, der sich regelmäßig nach außen meldet

Status: angenommen, Dezember 2026

## Kontext
Ausfälle blieben unbemerkt: Scheiterte `make follow`, stand das nur im Protokoll des Containers. Die Website sieht
dabei normal aus, nur die Daten altern. Geofabrik hält Änderungen etwa drei Monate vor, danach hilft nur ein neuer
Import. Einen zweiten Server für die Überwachung gibt es nicht.

## Entscheidung
- **Ein Dienst prüft alles:** `make monitor` prüft alle 5 Minuten Datenstand, Durchgänge, Warteschlange, Downloads,
  Webserver, Kacheldienst und Festplatte. `make health` zeigt dasselbe einmal an.
- **Meldung nach außen:** Ist alles in Ordnung, ruft der Dienst `HEALTHCHECK_URL` auf, nach drei gescheiterten
  Prüfungen in Folge dieselbe Adresse mit `/fail`. Den Alarm verschickt der externe Dienst, auch wenn die Meldung
  ausbleibt. So fällt auch der Ausfall des ganzen Servers auf. Der Aufbau ist der von healthchecks.io, das sich
  auch selbst betreiben lässt.
- **Protokoll:** `meta.follow` hält jeden Durchgang fest, auch gescheiterte und solche ohne Neues.
- **Früherer neuer Versuch:** Scheitert die Abfrage, versucht es `make follow` zum nächsten Termin erneut, bei eigenen
  Fehlern nach spätestens einer Stunde ([ADR 0024](0024-taegliche-aenderungen.md)).
- **Eigene Rolle:** Der Dienst meldet sich als `parkraum_monitor` an und kann nichts ändern. Er liest `meta.cell`,
  `meta.follow`, `meta.run_stage`, die Tabellen in `osm` und die Statistik des Datenbankservers. Bei `osm` gilt das
  für das ganze Schema, weil jeder Import die Tabellen neu anlegt. `make health` nutzt weiter den Nutzer `parkraum`.
- **Schwellen im Code:** Sie stehen in `health.py`. In `parameters.toml` würde jede Änderung alles neu berechnen.

## Folgen
- Nach außen gehen nur kurze Befunde wie „Downloads: 31 h alt“, keine Fehlermeldungen und keine Zugangsdaten.
- Der externe Dienst meldet nur den Wechsel zwischen gut und schlecht. Besteht schon ein Problem, löst ein zweites
  keinen neuen Alarm aus.
- Ob die Website aus dem Internet erreichbar und ihr Zertifikat gültig ist, sieht der Dienst von innen nicht.

## Verworfen
- **Prometheus und Grafana:** Bei einem Lauf am Tag zeigen sie über die Pipeline wenig. Sie lohnen sich, sobald
  Antwortzeiten einer öffentlichen Website zählen, und liefen auf demselben Server.
- **Meldung direkt aus `make follow`:** käme nur einmal am Tag und sagte nichts über Webserver und Festplatte.
- **View statt Befehl:** Eine View auf die Tabelle von osm2pgsql könnte den nächsten Import verhindern, der sie ersetzt.
