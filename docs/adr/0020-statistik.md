# 0020: Statistik je Gebiet, berechnet auf Abruf

Status: angenommen, Dezember 2026

## Kontext
Viele Nutzer brauchen keine Geometrien, sondern Zahlen für ihre Stadt, ihren Bezirk oder Ortsteil. Die Grenzen
liegen mit `boundary=administrative` schon im OSM-Bestand.

## Entscheidung
- **Gebiete** sind alle Regionen und alle Verwaltungsgrenzen, die zu mindestens 99 % in einer einzelnen Region
  liegen (`statistics_min_cover`). Von anderen wäre nur ein Teil berechnet und die Summe zu klein.
- **Unvollständige Grenzen** fehlen. Im Ausschnitt von Berlin bliebe von Brandenburg sonst nur das Loch um
  Berlin übrig, mit den Zahlen von Berlin.
- **Zuordnung:** Ein Stellplatz zählt dort, wo sein Punkt liegt. Bordsteine und Parkstreifen zählen ganz dort,
  wo ihre Mitte liegt, Parkplätze abseits der Straße mit einem Punkt auf ihrer Fläche. So ergeben die Bezirke
  zusammen die Stadt.
- **Datenlage** steht neben jeder Zahl: `coverage_percent` für die erfassten Straßenseiten,
  `parking_km_without_capacity` für Parkstreifen ohne berechenbare Kapazität und `open_cells` für Kacheln, die
  noch auf eine Berechnung warten.
- **Vergleichbar** (`is_comparable`) ist ein Gebiet erst, wenn 75 % der Straßenseiten erfasst sind
  (`statistics_min_coverage`). Darunter wirkt es parkplatzarm, obwohl nur Angaben fehlen. Der Wert ist gesetzt,
  nicht hergeleitet: In Berlin liegen alle Ortsteile über 85 %.
- **Straße und Parkplätze** bleiben getrennt ([ADR 0015](0015-parkplaetze.md)).
- **Berechnet** wird bei jedem Export und mit `parkraum statistics`, nicht bei jedem Lauf. Für Berlin dauert das
  rund 13 s, bei Aktualisierungen im Minutentakt wäre das zu viel.

## Folgen
- Berlin (Dezember 2026) hat 116 Gebiete. Die Summe der zwölf Bezirke stimmt genau mit der ganzen Stadt überein.
- `api.statistics` ist so alt wie der letzte Aufruf, der Zeitpunkt steht in `calculated_at`.
- Ein Gebiet, das erst mehrere Regionen zusammen abdecken, fehlt.
- Die Grenze einer Region ist eine Kopie, die der Verwaltungsgebiete folgt OSM. Nach einer Grenzänderung können
  beide leicht abweichen.

Verworfen: Teilsummen je Kachel fortzuschreiben. Das wäre schneller, müsste aber auch Änderungen an Grenzen
verfolgen. Für ganz Deutschland kann es nötig werden.
