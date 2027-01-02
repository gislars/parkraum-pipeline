# Sicherheit

Schwachstellen bitte nicht als öffentliches Issue melden, sondern auf GitHub über
„Security → Report a vulnerability“.

## Schutzmaßnahmen
- Die Datenbank ist nur über `127.0.0.1` erreichbar, das Passwort wird zufällig erzeugt.
- Für Kartendienste gibt es die Rolle `parkraum_reader`: Sie liest nur `api` und `processing`.
- Der Prüfdienst (`make monitor`) liest mit der Rolle `parkraum_monitor` nur Datenstand, Durchgänge,
  Warteschlange und die OSM-Rohdaten.
- Kacheldienst und API melden sich mit dieser Rolle an. Von außen erreichbar ist nur der Webserver davor, und auch
  der voreingestellt nur über `127.0.0.1`.
- Pipeline, Webserver, Kacheldienst und API laufen ohne Root, ohne Capabilities und mit schreibgeschütztem
  Dateisystem.
- Die CI prüft Abhängigkeiten, Docker-Images, Workflows und Zugangsdaten, auch wöchentlich ohne neue Commits.

## Betrieb im Internet
- Kacheldienst und API werden mit aktuellem Go und aktuellen Bibliotheken selbst gebaut
  ([ADR 0031](docs/adr/0031-dienste-selbst-bauen.md)). Nach einem Update des Projekts `make serve` ausführen, damit
  sie neu gebaut werden. `make security` meldet behebbare Lücken der Stufen HIGH und CRITICAL.
- Bekannt und ohne verfügbare Korrektur ist CVE-2026-32286: Eine manipulierte Datenbank könnte beide Dienste abstürzen
  lassen. Sie verbinden sich nur mit der eigenen.
- Vor den Webserver (`make serve`) gehört ein Reverse Proxy mit TLS. Er muss `Host` und `X-Forwarded-Proto`
  weitergeben, sonst nennt die API falsche Adressen, und `X-Real-IP`, sonst begrenzt der Webserver keine Anfragen.
- Vorlagen für nginx und für Sperren mit fail2ban liegen in [proxy](proxy/README.md)
  ([ADR 0030](docs/adr/0030-missbrauch.md)).
- Die Protokolle des Reverse Proxy enthalten IP-Adressen. Aufbewahrung und Sperren gehören in die
  Datenschutzerklärung.
- Der Webserver zählt Seitenaufrufe, Downloads und verweisende Domains ohne Kennung einzelner Besucher. Für die Limits
  und die Anzahl aktiver Adressen hält er IP-Adressen kurz im Arbeitsspeicher ([ADR 0039](docs/adr/0039-nutzung.md)).
  Sein eigenes Protokoll enthält Browser und verweisende Seite, begrenzt nach Größe statt nach Zeit. Auch das gehört in
  die Datenschutzerklärung.
- `PUBLIC_URL` in `.env` auf die öffentliche Adresse setzen. Sie steht in `exports.json`.
- Weitere Dienste mit einem eigenen Login betreiben, der Mitglied von `parkraum_reader` ist, nie mit dem Nutzer
  `parkraum`.
- `HEALTHCHECK_URL` wie ein Passwort behandeln: Wer sie kennt, kann „alles in Ordnung“ melden. Der externe Dienst
  erfährt kurze Befunde wie „Downloads: 31 h alt“, aber keine Fehlermeldungen.
- Grafana (`make metrics`) verlangt keine Anmeldung. Den Port nie nach außen freigeben, sondern einen SSH-Tunnel nutzen.
- Für die Messwerte lesen `node` das Dateisystem und `monitor` das Verzeichnis `/sys` des Servers, beide nur lesend
  und ohne Root. Den Docker-Socket bekommt kein Container.
- Die Kartenansicht der API lädt OpenLayers von openlayers.org, die Karten laden den Hintergrund von basemap.de.
  Auf der großen Karte lassen sich OpenStreetMap, openstreetmap.de, OpenFreeMap und Luftbilder der Länder wählen, sie
  laden erst dann. Alle Anbieter sehen dadurch die IP-Adressen der Besucher.
