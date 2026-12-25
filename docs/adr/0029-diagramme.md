# 0029: Prometheus und Grafana für den Verlauf

Status: angenommen, Dezember 2026. Ergänzt [0026](0026-monitoring.md).

## Kontext
Der Prüfdienst sagt, ob gerade alles in Ordnung ist. Ob die Website langsamer wird, wie viele Anfragen kommen oder wann
der Speicher knapp war, zeigt er nicht. Die Website ist inzwischen öffentlich, der Server hat 7,6 GB Arbeitsspeicher
ohne Swap.

## Entscheidung
- **Prometheus** sammelt alle 30 Sekunden Werte und behält sie 90 Tage, höchstens 5 GB. **Grafana** zeigt ein Dashboard,
  das im Repository liegt, und ein zweites für Server und Container.
- **Eigene Messwerte statt weiterer Exporter:** Der Prüfdienst liefert Werte zu Pipeline und Datenbank
  (`metrics.py`), der Webserver zählt Anfragen selbst (`web/metrics.js`). Fertig dazu kommen nur node_exporter für
  den Server und blackbox_exporter für Antwortzeiten und Zertifikat.
- **Container ohne Zugriff auf Docker:** Der Prüfdienst liest ihren Verbrauch aus `/sys` des Servers (`system.py`) und
  fragt ihre Namen im Docker-Netz ab.
- **Updates per Skript:** `monitoring/server.sh` zählt sie auf dem Server als normaler Nutzer und schreibt das Ergebnis
  nach `output/`. Aus einem Container ginge das nur mit Zugriff auf `/run`, wo auch der Docker-Socket liegt.
- **Ein Weg für Alarme:** Der Prüfdienst fragt Prometheus nach Alarmen und meldet sie wie alles andere nach außen. Ein
  Alertmanager entfällt.
- **Grafana ohne Anmeldung,** nur zum Ansehen und nur auf `127.0.0.1`. Zugriff von außen per SSH-Tunnel. So gibt es kein
  weiteres Passwort.
- **Speichergrenzen** für jeden Container, zusammen gut 1,1 GB.
- **Profil in `compose.yaml`** statt eines eigenen Projekts: Die Dienste brauchen dasselbe Netz und dieselbe `.env`, sie
  lassen sich trotzdem einzeln starten und beenden.

## Folgen
- Gezählt werden Art, Status und Dauer der Anfragen, keine IP-Adressen und keine einzelnen Adressen.
- Ein Neustart des Webservers setzt die Zähler auf null, Prometheus rechnet damit richtig weiter.
- Änderungen am Dashboard gehören in die Datei, in Grafana lassen sie sich nicht speichern.
- node_exporter sieht das Dateisystem des Servers, aber nur lesend und als Nutzer ohne Rechte.

## Verworfen
- **cAdvisor:** bräuchte für dieselben Werte weitreichende Rechte auf dem Server und mehr Speicher als alle anderen
  Exporter zusammen.
- **postgres_exporter:** viele Werte, die niemand ansieht, und ein weiterer Dienst mit Datenbankzugang.
- **Auswertung der Protokolle:** Sie enthalten IP-Adressen und bräuchten einen Dienst mit Zugriff auf Docker.
