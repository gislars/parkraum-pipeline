# Datenmodell

Alle Geometrien in `api` sind EPSG:4326, Längen in Metern.

## IDs
IDs bleiben über alle Läufe gleich, solange das OSM-Objekt besteht:

| ID | Bildung |
|---|---|
| `kerb_line.id` | `way_id` · 2, rechts + 1 |
| Streifen | OSM-ID · 8 + Art: Way links 0, rechts 1; Fläche 2, zweite Reihe 3; Relation 4 und 5 |
| `segment.id` | Streifen · 1000 + Abschnitt in Zeichenrichtung |
| `space.id` | `segment.id` · 10000 + laufende Nummer |

Kommt ein Abschnitt hinzu, etwa durch eine neue Zufahrt, verschieben sich die Nummern dahinter. Zum
dauerhaften Verknüpfen sind `way_id` und `side` oder `area_id` deshalb besser geeignet.

`space.id` kann größer als 2^53 sein. JavaScript rundet solche Zahlen, dort als Text übergeben.

## api.segment
Zusammenhängender Parkstreifen ohne Kreuzungen, Zufahrten und Querungen.

| Spalte | Bedeutung |
|---|---|
| `way_id`, `side` | OSM-Way und Straßenseite in Zeichenrichtung (`left`, `right`) |
| `area_id` | OSM-ID der separat erfassten Parkfläche (negativ bei Relationen), sonst leer |
| `highway`, `name`, `surface`, `operator_type`, `width_m` | Angaben der Straße; Breite getaggt oder angenommen |
| `position` | Wo geparkt wird: `lane`, `street_side`, `on_kerb`, `half_on_kerb`, … |
| `orientation` | `parallel`, `diagonal`, `perpendicular` oder leer |
| `length_m` | Länge des Streifens |
| `capacity` | Stellplätze; leer, wenn die Ausrichtung und ein Kapazitäts-Tag fehlen |
| `capacity_source` | `tag` (aus OSM verteilt) oder `estimated` (aus der Länge) |
| `disabled` | Behindertenparkplatz (`designated`, `private`), nur bei Parkflächen |
| `fee`, `fee_conditional`, `access`, `zone`, `maxstay`, `restriction`, `restriction_conditional` | Regeln, unverändert aus OSM |

## api.space
Ein Punkt je Stellplatz mit `segment_id` und `angle_deg` (Fahrzeugrichtung, 0 = Norden, im
Uhrzeigersinn). Ihre Anzahl entspricht immer der Summe von `api.segment.capacity`.

## api.kerb_line
Vollständige Bordsteinlinie jeder Straßenseite, auch ohne Parken. `status`:

| Wert | Bedeutung |
|---|---|
| `parking` | Parken ist erfasst, Details in `api.segment` |
| `no_parking` | Parken ist verboten oder nicht möglich |
| `separate` | Parkfläche ist als eigenes Objekt erfasst, siehe `area_id` in `api.segment` |
| `unknown` | in OSM nicht erfasst |

## api.region
Angelegte Regionen mit `name`, `source` (Herkunft der Grenze) und `geom`. Objekte einer Region findet
man über die Lage. Das Ergebnis reicht etwas über die Grenze hinaus, siehe
[Architektur](architektur.md#regionen-und-kacheln).

## api.tag_issue
Auffällige Tags für die Datenpflege. `osm_type` und `osm_id` nennen das Objekt, `side` ist bei
Parkflächen leer.

| Code | Bedeutung |
|---|---|
| `side_and_both` | `parking:left/right` widerspricht `parking:both`; die Seite gilt |
| `orientation_assumed` | Ausrichtung fehlt, `parallel` angenommen |
| `orientation_unusable` | Ausrichtung fehlt oder ist unbekannt, keine Schätzung |
| `capacity_unusable` | Kapazität ist keine Zahl |
| `area_without_road` | Keine Straße im Umkreis der Parkfläche, sie wird nicht verarbeitet |
