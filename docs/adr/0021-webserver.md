# 0021: Ein Webserver für die alte und die neue Schnittstelle

Status: angenommen, Dezember 2026

## Kontext
Die Projektseite parkraum.osm-verkehrswende.org und der Atlas (TILDA) lesen Kacheln und Dateien von
vts.mapwebbing.eu. Sie sollen ohne Änderung weiterlaufen. Neue Anwendungen sollen dagegen nicht an die alten
Spalten gebunden sein.

## Entscheidung
- **Zwei Schemas:** `processing` bildet die alte Schnittstelle nach und bleibt unverändert, bis Projektseite und
  Atlas auf `api` umgestellt sind. Danach kann es entfallen. `api` ist die neue und wächst weiter. Beide lesen dasselbe Ergebnis, gerechnet wird nur einmal.
- **Auch die Eigenheiten bleiben:** `numeric` kommt in Kacheln als Text an, und die Filter des Atlas vergleichen mit
  Text. Er ruft zehn `buffer_*`-Layer in einer Anfrage ab, fehlt einer, scheitern alle.
- **Fertige Dienste:** pg_tileserv für Kacheln wie bisher, pg_featureserv für die API nach dem Standard OGC API
  Features. QGIS kann beide direkt einbinden. Beide lesen mit einer Rolle, die nur diese Schemas sieht.
- **nginx davor** fasst alles unter einer Adresse zusammen und speichert Kacheln zwischen, bis sich
  ihre Daten ändern ([ADR 0023](0023-kachelspeicher.md)).
- **Eigene Website** ohne Build-Schritt, MapLibre liegt mit Prüfsumme im Image. Sie nutzt nur `api` und die
  Downloads, zeigt also zugleich, was damit geht.

## Folgen
- Alte Layer lassen sich nur ändern, wenn Projektseite und Atlas mitziehen.
- `processing.boundaries_stats` kennt wie früher nur die Ebenen 4, 9 und 10, `api.statistics` alle.
- Einzelne Objekte liefert die API nicht unter `/items/<id>`, weil Views keinen Primärschlüssel haben. Es geht
  über den Filter `?id=`.
- TLS gehört in einen Reverse Proxy davor ([Sicherheit](../../SECURITY.md)). Anfragen begrenzt der Webserver selbst
  ([ADR 0030](0030-missbrauch.md)).

Verworfen: eine selbst geschriebene API. Sie müsste gepflegt werden und könnte zunächst nicht mehr.
