# Sicherheit

Schwachstellen bitte nicht als öffentliches Issue melden, sondern auf GitHub über
„Security → Report a vulnerability“.

## Schutzmaßnahmen
- Die Datenbank ist nur über `127.0.0.1` erreichbar, das Passwort wird zufällig erzeugt.
- Für Kartendienste gibt es die Rolle `parkraum_reader`: Sie liest nur `api` und `processing`.
- Kacheldienst und API melden sich mit dieser Rolle an. Von außen erreichbar ist nur der Webserver davor, und auch
  der voreingestellt nur über `127.0.0.1`.
- Der Pipeline-Container läuft ohne Root, ohne Capabilities und mit schreibgeschütztem Dateisystem.
- Die CI prüft Abhängigkeiten, Docker-Image, Workflows und Zugangsdaten, auch wöchentlich ohne neue Commits.

## Betrieb im Internet
- Die fertigen Images von Kacheldienst und API sind von 2025 und enthalten Bibliotheken mit bekannten Lücken, neuere
  gibt es nicht. `make security` prüft sie deshalb nicht mit. Sie laufen ohne Capabilities, mit schreibgeschütztem
  Dateisystem und reinem Lesezugriff. Vor dem öffentlichen Betrieb sollten sie mit aktuellem Go selbst gebaut werden.
- Vor den Webserver (`make serve`) gehört ein Reverse Proxy mit TLS. Er muss `Host` und `X-Forwarded-Proto`
  weitergeben, sonst nennt die API falsche Adressen, und `X-Real-IP`, sonst begrenzt der Webserver keine Anfragen.
- Vorlagen für nginx und für Sperren mit fail2ban liegen in [proxy](proxy/README.md)
  ([ADR 0030](docs/adr/0030-missbrauch.md)).
- Die Protokolle des Reverse Proxy enthalten IP-Adressen. Aufbewahrung und Sperren gehören in die
  Datenschutzerklärung.
- `PUBLIC_URL` in `.env` auf die öffentliche Adresse setzen. Sie steht in `exports.json`.
- Weitere Dienste mit einem eigenen Login betreiben, der Mitglied von `parkraum_reader` ist, nie mit dem Nutzer
  `parkraum`.
- `HEALTHCHECK_URL` wie ein Passwort behandeln: Wer sie kennt, kann „alles in Ordnung“ melden. Der externe Dienst
  erfährt kurze Befunde wie „Downloads: 31 h alt“, aber keine Fehlermeldungen.
- Grafana (`make metrics`) verlangt keine Anmeldung. Den Port nie nach außen freigeben, sondern einen SSH-Tunnel nutzen.
- Für die Messwerte lesen `node` das Dateisystem und `monitor` das Verzeichnis `/sys` des Servers, beide nur lesend
  und ohne Root. Den Docker-Socket bekommt kein Container.
- Die Kartenansicht der API lädt OpenLayers von openlayers.org, die Karten laden den Hintergrund von basemap.de.
  Beide Anbieter sehen dadurch die IP-Adressen der Besucher.
