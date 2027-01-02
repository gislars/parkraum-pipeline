# Architekturentscheidungen

Ein ADR hält fest, was entschieden wurde und warum.

- **Aufbau:** Kontext, Entscheidung, Folgen. Dazu bei Bedarf Messung vor der Entscheidung und Verworfen am Schluss, weiter
  unterteilt nur mit `###`.
- **Allgemein:** Regeln gelten für alle Fälle, nicht für einzelne Flächen oder Straßen. Ein Beispiel darf das Problem zeigen,
  aber ohne OSM-IDs: Was dort erfasst ist, ändert sich.
- **Änderungen:** Wird anders entschieden, entsteht ein neues ADR, das alte bekommt den Status „ersetzt durch …“. Kommt nur
  ein Fall hinzu, wird er in die vorhandenen Abschnitte eingearbeitet.
- **Messwerte** nur, wenn sie die Entscheidung begründen: mit Datum, möglichst als Größenordnung und ohne spätere Anpassung.
  Werte aus Einstellungen nicht wiederholen, sondern Parameter oder Datei nennen.

1. [Neu beginnen und schrittweise übernehmen](0001-neustart.md)
2. [osm2pgsql, PostGIS und reines SQL](0002-technik.md)
3. [Bauen, prüfen, dann veröffentlichen](0003-veroeffentlichen.md) (ersetzt durch 0010)
4. [Eine Zeile je Straßenseite, Parameter an einer Stelle](0004-datenmodell.md)
5. [Bordstein am Fahrbahnrand](0005-bordstein.md) (ersetzt durch 0008)
6. [Nur ganze Fahrzeuge zählen](0006-kapazitaet.md)
7. [Kreuzungen über Straßenflächen freihalten](0007-kreuzungen.md)
8. [OSM-Linie in der Mitte der freien Fahrgasse](0008-fahrgasse.md)
9. [Separat erfasste Parkflächen als Streifen am Bordstein](0009-parkflaechen.md)
10. [Ein laufend aktualisierter Bestand, Regionen als Grenzen darin](0010-regionen.md)
11. [Haltestellen sperren nur ihre eigene Straßenseite](0011-haltestellen.md)
12. [Hindernisse auf den Parkstreifen versetzen](0012-hindernisse.md)
13. [Gleiche Streifen über mehrere Ways gemeinsam zählen](0013-verbundene-streifen.md)
14. [Parkregeln in Klassen einteilen](0014-parkregeln.md)
15. [Parkplätze und Garagen getrennt vom Straßenparken](0015-parkplaetze.md)
16. [Einzelne Stellplätze ersetzen ein Stück Parkstreifen](0016-einzelne-stellplaetze.md)
17. [Versetztes Parken zählt zur Hälfte](0017-versetztes-parken.md)
18. [Fußgängerzonen ohne Parktags sind keine Datenlücke](0018-fussgaengerzonen.md)
19. [Carsharing-Plätze zählen mit, Stationen nicht](0019-carsharing.md)
20. [Statistik je Gebiet, berechnet auf Abruf](0020-statistik.md)
21. [Ein Webserver für die alte und die neue Schnittstelle](0021-webserver.md)
22. [Ladesäulen reservieren den Parkstreifen neben sich](0022-ladesaeulen.md)
23. [Nur geänderte Kacheln verlieren ihre Gültigkeit](0023-kachelspeicher.md)
24. [Tägliche OSM-Änderungen von Geofabrik](0024-taegliche-aenderungen.md)
25. [PostgreSQL 19 mit eigenem Volume je Hauptversion](0025-postgresql-19.md)
26. [Ein Prüfdienst, der sich regelmäßig nach außen meldet](0026-monitoring.md)
27. [Verlauf der Erfassung aus der OSM-Historie](0027-verlauf.md)
28. [Mehr Abstand an Radwegen und Wendeplätzen](0028-radwege-und-wendeplaetze.md)
29. [Prometheus und Grafana für den Verlauf](0029-diagramme.md)
30. [Limits im Webserver, Sperren auf dem Server](0030-missbrauch.md)
31. [Kacheldienst und API selbst bauen](0031-dienste-selbst-bauen.md)
32. [Gerader Bordstein an der Teilung in Richtungsfahrbahnen](0032-richtungsfahrbahnen.md)
33. [Gerade Parkflächen geben die Richtung vor](0033-richtung-der-parkflaechen.md)
34. [Straßenname und Parktags bestimmen die Straße mit](0034-strasse-der-parkflaechen.md)
35. [Schräge Parkflächen folgen ihrer Kante an der Straße](0035-schraege-parkflaechen.md)
36. [Parkflächen abseits des Bordsteins behalten ihre Länge](0036-laenge-der-parkflaechen.md)
37. [Straßennetz mit Parkdaten je Region](0037-strassennetz.md)
38. [Einschnitte und spitze Enden von Parkflächen abziehen](0038-form-der-parkflaechen.md)
39. [Nutzung der Website zählen, ohne Besucher zu verfolgen](0039-nutzung.md)
40. [Stellplätze eingezeichneter Parkflächen aus Fläche und Tiefe](0040-stellplaetze-der-parkflaechen.md)
41. [Dashboards nach Thema und ein Verlauf der Hinweise](0041-dashboards-und-hinweise.md)
42. [Straßenabschnitte enden nicht am Straßentyp](0042-strassenabschnitte.md)
43. [Fehlende Ausrichtung von Parkflächen aus Way und Tiefe](0043-fehlende-ausrichtung.md)
