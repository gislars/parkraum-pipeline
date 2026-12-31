# 0006: Nur ganze Fahrzeuge zählen

Status: angenommen, Dezember 2026. Für eingezeichnete Parkflächen gilt [0040](0040-stellplaetze-der-parkflaechen.md).

## Kontext
Bisher rundete eine Tabelle kaufmännisch, eine andere ab. Auf 9 m wurden so zwei Fahrzeuge längs
gezählt, obwohl sie 9,6 m brauchen. Segmente und Stellplätze ergaben verschiedene Summen.
[Issue #46](https://github.com/osmberlin/osm-parking-processing/issues/46) legte bereits das Abrunden
nahe, und die [Straßenraumkarte v2](https://github.com/osmberlin/strassenraumkarte) rundet ebenfalls ab.

## Entscheidung
Kapazität = abgerundet((Länge − Platzbedarf) / Abstand) + 1. Stellplätze entstehen aus dieser Zahl.
Eine erfasste Kapazität hat Vorrang und wird nach Länge verteilt; ihre Summe bleibt exakt.
Über `street_max_capacity` (500) je Straßenseite oder Parkfläche gilt sie als Tippfehler: Sie zählt wie keine Angabe und
steht in `api.tag_issue`. In Berlin sind höchstens 120 erfasst. Für Parkplätze und Parkhäuser gilt die Grenze nicht.

## Folgen
Segmente und Stellplätze stimmen überein, das wird vor jedem Veröffentlichen geprüft. Die Werte sind
tendenziell niedriger als bisher.
