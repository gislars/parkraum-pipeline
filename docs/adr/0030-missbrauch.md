# 0030: Limits im Webserver, Sperren auf dem Server

Status: angenommen, Dezember 2026. Ergänzt [0021](0021-webserver.md) und [0029](0029-diagramme.md).

## Kontext
Die Protokolle vom Dezember 2026 zeigen vor allem Suchen nach Sicherheitslücken, einzelne Adressen mit mehreren Hundert
Anfragen je Sekunde. Dazu kommen Bots von Suchmaschinen und KI-Anbietern. Von drei öffentlichen Adressen desselben
Dienstes war nur eine begrenzt. Die Daten sind offen und sollen es bleiben, auch für QGIS, TILDA und Skripte.

## Entscheidung
- **Limits im Webserver** (`web/limits.conf`) statt im Reverse Proxy: Sie gelten für jede öffentliche Adresse, liegen im
  Repository und zählen in den Messwerten mit. Der Proxy nennt den Besucher mit `X-Real-IP`.
- **Nach Aufwand:** Kacheln und Seiten 50 Anfragen je Sekunde, die API 10, jeweils mit Reserve für kurze Spitzen. Bei
  Downloads höchstens 10 zugleich, ab 10 MB je Datei mit 5 MB/s. Wer darüber liegt, bekommt 429 mit `Retry-After`.
- **Obergrenze für alle zusammen** gegen Scraper mit vielen Adressen: Kacheldienst und API bearbeiten je höchstens 40
  Anfragen zugleich, 20 je Besucher. Weitere bekommen sofort 503, statt sich zu stauen. Gezählt wird Gleichzeitiges
  statt Anfragen je Sekunde, weil eine Anfrage je nach Gebiet sehr verschieden lange rechnet. Kacheln aus dem
  Zwischenspeicher, Seiten und Downloads zählen nicht mit.
- **Bots:** `robots.txt` erlaubt die Seiten und schließt die Daten aus. Bekannte Bots, die trotzdem Daten holen,
  bekommen 403, Scanner auf jeder Seite.
- **Sperren mit fail2ban** auf dem Server (`proxy/fail2ban`) für Suchen nach Sicherheitslücken und für dauerndes
  Überschreiten der Limits. Viele 404 allein genügen nicht, das trifft auch veraltete Einbindungen.
- **Messwerte:** 403 und 429 werden einzeln gezählt, viele davon lösen einen Alarm aus. Wie viele Adressen fail2ban
  gerade sperrt, schreibt `proxy/fail2ban/bans.sh` jede Minute nach `output/`, nur die Anzahl je Regel. Nur root darf
  fail2ban fragen, deshalb läuft das nicht im Prüfdienst.

## Folgen
- Ohne `X-Real-IP` begrenzt der Webserver nicht. Sein Port darf nur für den Proxy erreichbar sein, sonst ließe sich die
  Angabe fälschen.
- Limits gelten bei IPv6 für das /64-Netz, fail2ban sperrt dagegen einzelne Adressen.
- Bei einem Ansturm trifft die Obergrenze auch echte Besucher. Sie sehen dann nur gespeicherte Kacheln, und der Alarm
  zu gescheiterten Anfragen meldet es.
- Der User-Agent lässt sich fälschen. Die Liste hält nur Bots auf, die sich zu erkennen geben.
- Suchmaschinen sehen die Seiten ohne die Zahlen, die sie über die API nachladen.

## Verworfen
- **Captcha oder Rechenaufgabe im Browser:** QGIS, andere Websites und Skripte könnten die Daten nicht mehr lesen.
- **API-Schlüssel:** Bestehende Einbindungen brächen, und jemand müsste Schlüssel verwalten.
- **CrowdSec:** ein weiterer Dienst auf einem Server mit wenig Speicher, der voreingestellt Adressen nach außen meldet.
- **CDN davor:** Der gesamte Verkehr liefe über einen fremden Anbieter.
