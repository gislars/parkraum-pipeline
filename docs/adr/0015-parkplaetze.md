# 0015: Parkplätze und Garagen getrennt vom Straßenparken

Status: angenommen, Dezember 2026

## Kontext
Abseits der Straße kennt OSM Parkplätze, Garagen, Parkhäuser und Tiefgaragen, meist ohne Kapazität (Issues
[#11](https://github.com/osmberlin/osm-parking-processing/issues/11),
[#71](https://github.com/osmberlin/osm-parking-processing/issues/71) und
[#72](https://github.com/osmberlin/osm-parking-processing/issues/72)). Die alte Pipeline rechnete für jede Art
mit 12,2 m² je Stellplatz. Auf Parkplätzen über 200 m² ergibt das mehr als doppelt so viele wie erfasst.

## Entscheidung
- **Eigene Tabellen:** `api.parking_lot` und `api.parking_entrance`. Die Zahlen an der Straße sind viel
  genauer und bleiben deshalb getrennt.
- **Kapazität** aus dem Tag. Sonst zählen eingezeichnete Stellplätze, wenn sie mindestens 30 % der Fläche
  bedecken, dann die Schätzung eines Mappers (`est_capacity`). Sonst wird aus der Fläche geschätzt.
- **Fläche je Stellplatz** nach Art. Garagen, Carports, Parkhäuser und Tiefgaragen nach dem
  [Methodenbericht](https://parkraum.osm-verkehrswende.org/project-prototype-neukoelln/report/) der
  Parkraumkarte Neukölln. Parkplätze nach Größe in drei Stufen, abgeleitet aus Berliner Flächen mit
  erfasster Kapazität, denn große enthalten mehr Fahrwege.
- **Etagen** zählen nur bei Parkhäusern. Bei Tiefgaragen beschreibt `building:levels` das Haus darüber.
- **Nichts doppelt:** Von zwei Objekten gleicher Art, die sich zu mehr als der Hälfte überdecken, zählt das
  größere. Einzelne Stellplätze zählen nur außerhalb von Parkplätzen und Parkflächen an der Straße.
  Parkstreifen auf dem Parkplatz verringern dessen Schätzung. Ein Carport, der mindestens zur Hälfte auf einer gezählten
  Parkfläche an der Straße steht, zählt nur dort: Beide Objekte sind in OSM richtig, gemeint sind dieselben Stellplätze.
- **Zugang:** Ohne `access` ist er `other`. An der Straße gilt dann `public`, hier wäre das falsch.
- **Einfahrten** zählen nicht mit, auch nicht mit Kapazitäts-Tag: Eine Garage kann mehrere haben.

## Folgen
In Berlin (Dezember 2026) sind es 42.344 Objekte mit 534.118 Stellplätzen, davon 85 % geschätzt und nur 15 %
öffentlich zugänglich. Das Straßenparken ändert sich nicht.

Bei Objekten mit bekannter Kapazität trifft die Schätzung die Summe auf Parkplätzen auf etwa 5 %, bei Garagen
liegt sie 3 % darunter. Unsicher bleiben Parkhäuser (13 % darunter, oft fehlen die Etagen oder sie gelten für
ein ganzes Hochhaus) und Tiefgaragen (25 % darunter, nur 19 Vergleichsfälle). Tiefgaragen, von denen nur die
Einfahrt erfasst ist, fehlen in der Summe.

`est_capacity` ohne `capacity` haben in Berlin 183 Parkplätze. Auf zweien davon zählen eingezeichnete Stellplätze, auf
den übrigen 181 steigt die Summe von 11.346 auf rund 12.660. `capacity_source` ist dort `tag_estimated`.

Einzelne Stellplätze direkt an der Straße regelt [ADR 0016](0016-einzelne-stellplaetze.md).
