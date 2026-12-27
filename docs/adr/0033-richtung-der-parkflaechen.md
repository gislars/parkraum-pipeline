# 0033: Gerade Parkflächen geben die Richtung vor

Status: angenommen, Dezember 2026. Ergänzt [0009](0009-parkflaechen.md).

## Kontext
Kurz vor einem Knoten knickt die OSM-Linie oft ab, um ihn zu treffen, die Straße selbst aber nicht. Der Streifen einer
Parkfläche folgte dem Bordstein und knickte mit, obwohl die Fläche gerade eingezeichnet ist, etwa in der
Sebastianstraße am Alfred-Döblin-Platz.

## Entscheidung
- **Richtung der Kante:** Der Streifen einer geraden Fläche ist eine gerade Linie parallel zu ihrer längsten Kante. Seine
  Mitte bleibt im selben Abstand zur Straße, seine Länge ist die der Fläche in dieser Richtung, höchstens die bisherige.
- **Gerade** ist eine Fläche, wenn eine Kante den Anteil `area_straight_share` ihrer Länge einnimmt. Gebogene folgen weiter
  dem Bordstein.
- **Nur echte Abweichungen:** Unter `area_straight_m` bleibt alles wie bisher, über rund 30° (`area_turn_min_cosine`) auch.
  Dann passt die Fläche nicht zu dieser Straße oder ist ungenau gezeichnet.

## Folgen
Parken, das nur an der Straßenlinie erfasst ist, hat keine eigene Richtung und folgt weiter dem Bordstein. Eine schief
gezeichnete Fläche ergibt bis zu dieser Grenze einen schiefen Streifen. In Nord-Neukölln
entfallen 3 von 26.357 Stellplätzen.
