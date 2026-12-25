# 0031: Kacheldienst und API selbst bauen

Status: angenommen, Dezember 2026. Ergänzt [0021](0021-webserver.md).

## Kontext
Die fertigen Images von pg_tileserv und pg_featureserv sind von 2025. Trivy meldet darin zusammen über 100 behebbare
Lücken der Stufen HIGH und CRITICAL, in Go, in Bibliotheken und im Basisimage. Neuere Images gibt es nicht. Auch
der letzte Stand der Quellen legt veraltete Bibliotheken fest.

## Entscheidung
- **Selbst bauen** in `web/tileserv` und `web/featureserv`, aus dem jeweils letzten Stand der Quellen. Quellen und
  Go-Image sind per Prüfsumme festgelegt, die Bibliotheken in `go.mod` und `go.sum`.
- **Kein Basisimage:** Das Ergebnis enthält nur Programm, Vorlagen und Lizenz.
- **Gleiche Ausgabe:** Adressen, Einstellungen und Antworten bleiben. Dafür passt `source.patch` pg_featureserv an
  neuere Versionen von kin-openapi und pgx an. Ohne die Anpassung kämen Listen wie `restrictions` in anderer Form an.
- **Absturz behoben:** pg_tileserv leerte beim Einlesen der Ebenen seine Liste, während andere Anfragen sie lasen.
  Dann stürzte es ab oder meldete vorhandene Ebenen als unbekannt. `source.patch` tauscht die Liste in einem Schritt.
- **ANTLR bleibt alt**, weil der mitgelieferte Parser für `filter=` nur zu dieser Version passt.
- `make security` prüft beide Images, die CI damit auch jede Woche.

## Folgen
- Neue Lücken beheben wir selbst: Go-Version im `Dockerfile` erhöhen, Bibliotheken wie in
  [CONTRIBUTING](../../CONTRIBUTING.md#kacheldienst-und-api-aktualisieren) beschrieben. Dependabot schlägt nur neue
  Go-Images vor, denn `go.mod` liegt hier ohne die Quellen.
- `make serve` und `make setup` bauen beim ersten Mal rund eine halbe Minute länger.
- Eine Lücke der Stufe HIGH bleibt, weil es für pgx 4 keine Korrektur gibt: Eine manipulierte Datenbank könnte die
  Dienste abstürzen lassen (CVE-2026-32286). Sie sprechen nur mit der eigenen Datenbank.

## Verworfen
- **Auf pgx 5 umstellen:** behebt auch die letzte Lücke, verlangt aber größere Eingriffe in fremden Code.
- **Anderer Kacheldienst wie Martin:** Die alten Adressen und Eigenheiten müssten nachgebaut werden.
