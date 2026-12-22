# Datenmodell

Alle Geometrien in `api` sind EPSG:4326, Längen in Metern. IDs gelten nur innerhalb eines Laufs;
zum dauerhaften Verknüpfen `way_id` und `side` verwenden.

## api.segment
Zusammenhängender Parkstreifen ohne Kreuzungen, Zufahrten und Querungen.

| Spalte | Bedeutung |
|---|---|
| `way_id`, `side` | OSM-Way und Straßenseite in Zeichenrichtung (`left`, `right`) |
| `highway`, `name`, `surface`, `operator_type`, `width_m` | Angaben der Straße; Breite getaggt oder angenommen |
| `position` | Wo geparkt wird: `lane`, `street_side`, `on_kerb`, `half_on_kerb`, … |
| `orientation` | `parallel`, `diagonal`, `perpendicular` oder leer |
| `length_m` | Länge des Streifens |
| `capacity` | Stellplätze; leer, wenn die Ausrichtung und ein Kapazitäts-Tag fehlen |
| `capacity_source` | `tag` (aus OSM verteilt) oder `estimated` (aus der Länge) |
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
| `separate` | Parkfläche ist als eigenes Objekt erfasst (noch nicht verarbeitet) |
| `unknown` | in OSM nicht erfasst |

## api.tag_issue
Auffällige Tags für die Datenpflege.

| Code | Bedeutung |
|---|---|
| `side_and_both` | `parking:left/right` widerspricht `parking:both`; die Seite gilt |
| `orientation_assumed` | Ausrichtung fehlt, `parallel` angenommen |
| `orientation_unusable` | Ausrichtung fehlt oder ist unbekannt, keine Schätzung |
| `capacity_unusable` | Kapazität ist keine Zahl |
