# Sicherheit

Schwachstellen bitte nicht als öffentliches Issue melden, sondern auf GitHub über
„Security → Report a vulnerability“.

## Schutzmaßnahmen
- Die Datenbank ist nur über `127.0.0.1` erreichbar, das Passwort wird zufällig erzeugt.
- Für Kartendienste gibt es die Rolle `parkraum_reader`: Sie liest nur `api` und `legacy`.
- Der Pipeline-Container läuft ohne Root, ohne Capabilities und mit schreibgeschütztem Dateisystem.
- Die CI prüft Abhängigkeiten, Docker-Image, Workflows und Zugangsdaten, auch wöchentlich ohne neue Commits.

Einen Dienst nach außen immer mit einem eigenen Login betreiben, der Mitglied von
`parkraum_reader` ist, nie mit dem Nutzer `parkraum`.
