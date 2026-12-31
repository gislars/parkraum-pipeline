# 0009: Separat erfasste Parkflächen als Streifen am Bordstein

Status: angenommen, Dezember 2026

## Kontext
Viele Parkbuchten sind in OSM als eigene Fläche gezeichnet (`amenity=parking` mit `parking=street_side`,
`lane`, `on_kerb`, `half_on_kerb` oder `shoulder`). Die alte Pipeline ließ davon manche ohne erkennbaren
Grund weg ([#48](https://github.com/osmberlin/osm-parking-processing/issues/48)) und legte andere doppelt.

## Entscheidung
- Jede Fläche wird auf den nächsten Bordstein projiziert (höchstens 10 m entfernt), auch über mehrere
  Ways hinweg. Dabei bleibt der Streifen im gleichen Abstand zur Straße, auch wenn der Bordstein am
  nächsten Way anders liegt; ein seitlicher Sprung wäre sonst Parklänge. Danach gilt für sie derselbe Ablauf wie für Streifen der Straßenlinie.
- **Richtige Fahrbahn:** Liegt zwischen Fläche und Straße eine andere Fahrbahn, zählt der Bordstein der Straße nur, wenn kein
  anderer in Reichweite ist. Ohne `width` gelten Richtungsfahrbahnen oft als zu breit, dann reicht der Bordstein der
  Gegenfahrbahn sonst bis zur Fläche, etwa in der Oranienstraße.
- **Doppelt erfasst:** Die Fläche gilt, der Streifen der Straßenlinie wird dort ausgeschnitten. In
  Nord-Neukölln sind das 106 Fälle, meist einzelne Sonderplätze, 59 davon für Behinderte. TILDA macht
  es ebenso.
- **An Zufahrten:** Liegt im Umkreis keine andere Straße, zählt die Fläche an der nächsten Zufahrt
  (`highway=service`). Deren Bordstein dient nur als Hilfslinie: Er steht nicht in `api.kerb_line`, denn ohne
  Parktags ist eine Zufahrt keine Datenlücke. Flächen auf einem Parkplatz zählen dort mit.
- **Zugang:** Alle Flächen außer `access=private` zählen; `access` und `disabled` stehen als Spalten
  bereit. Taxistände zählen nicht, wie an der Straßenlinie. Beide belegen aber weiter ihren Platz.
- **Ausschnitte:** Nur Zufahrten und Querungen, die durch die Fläche führen, teilen sie. Der Abstand zur
  Kreuzung ist bereits eingezeichnet. Hindernisse in der Fläche kamen mit
  [ADR 0012](0012-hindernisse.md) hinzu.
- **Kapazität:** wie in [ADR 0006](0006-kapazitaet.md) aus der Länge am Bordstein, mindestens ein
  Fahrzeug je Fläche. Das trifft die erfasste Zahl in 78 % der Fälle genau; bei der ersten Messung waren
  es 71 % gegenüber 41 % mit der alten Schätzung „Fläche / 12,2 m²“.
- **Parkfläche in einer Parkfläche:** Beide zählen, und es gibt den Hinweis `area_duplicated`. In Berlin betrifft das 78
  Flächen mit 219 Stellplätzen an 37 Stellen. Welcher Eintrag stimmt, ist verschieden: Mal spart der kleinere die Bäume
  aus, mal ist er nur ein Teilstück mit eigener Regel. Behoben wird es deshalb in OSM.
- **Mittelstreifen:** Eine Reihe zählt einmal an der nächsten Straße. Ab 1,8 Parkstreifenbreiten Tiefe
  gelten zwei Reihen, eine je Seite. Alle 54 Flächen im Ausschnitt haben nur eine Reihe.

## Folgen
Parkplätze und Garagen kamen mit [ADR 0015](0015-parkplaetze.md) hinzu. Als Punkt an der Straße erfasste
Stellplätze mit [ADR 0016](0016-einzelne-stellplaetze.md).
