# Datenmodell

Alle Geometrien in `api` sind EPSG:4326, Längen in Metern.

## IDs
IDs bleiben über alle Läufe gleich, solange das OSM-Objekt besteht:

| ID | Bildung |
|---|---|
| `kerb_line.id` | `way_id` · 2, rechts + 1 |
| Streifen | OSM-ID · 8 + Art: Way links 0, rechts 1; Fläche 2, zweite Reihe 3; Relation 4 und 5; Punkt 6 |
| `segment.id` | Streifen · 1000 + Abschnitt in Zeichenrichtung |
| `space.id` | `segment.id` · 10000 + laufende Nummer |
| `parking_lot.id` | OSM-ID · 4 + Art: Way 0, Relation 1, Node 2 |
| `parking_entrance.id` | OSM-ID des Nodes |

Kommt ein Abschnitt hinzu, etwa durch eine neue Zufahrt, verschieben sich die Nummern dahinter. Zum
dauerhaften Verknüpfen sind `way_id` und `side` oder `area_id` und `node_id` deshalb besser geeignet.

`space.id` kann größer als 2^53 sein. JavaScript rundet solche Zahlen, dort als Text übergeben.

## api.segment
Zusammenhängender Parkstreifen ohne Kreuzungen, Zufahrten und Querungen, ein Segment je Way.

Läuft ein gleicher Streifen im nächsten Way weiter, werden die Fahrzeuge gemeinsam gezählt. Jedes gehört zu
dem Segment, in dem seine Mitte liegt. `capacity` kann deshalb um etwa eins von dem abweichen, was allein
in `length_m` passt, und an solchen Übergängen gibt es auch sehr kurze Segmente. Summen stimmen immer.

| Spalte | Bedeutung |
|---|---|
| `kerb_line_id` | Bordsteinlinie in `api.kerb_line`, an der der Streifen liegt |
| `way_id`, `side` | OSM-Way und Straßenseite in Zeichenrichtung (`left`, `right`) |
| `area_id` | OSM-ID der separat erfassten Parkfläche (negativ bei Relationen), sonst leer |
| `node_id` | OSM-ID des Stellplatzes, wenn er als Punkt erfasst ist ([ADR 0016](adr/0016-einzelne-stellplaetze.md)), sonst leer |
| `highway`, `name`, `surface`, `operator_type`, `width_m` | Angaben der Straße; Breite getaggt oder angenommen |
| `position` | Wo geparkt wird: `lane`, `street_side`, `on_kerb`, `half_on_kerb`, … |
| `orientation` | `parallel`, `diagonal`, `perpendicular` oder leer |
| `length_m` | Länge des Streifens in diesem Way |
| `capacity` | Stellplätze; leer, wenn die Ausrichtung und ein Kapazitäts-Tag fehlen |
| `capacity_source` | `tag` (aus OSM verteilt) oder `estimated` (aus der Länge) |
| `management` | Bewirtschaftung, siehe unten |
| `restrictions` | Dauerhafte Einschränkungen als Liste, leer ohne Einschränkung |
| `restrictions_temporary` | Einschränkungen, die nur zu bestimmten Zeiten gelten, mit denselben Werten |
| `access_type` | Für wen der Parkplatz gedacht ist, siehe unten |
| `is_staggered` | In schmalen Straßen wird mal links, mal rechts geparkt; `capacity` ist schon halbiert ([ADR 0017](adr/0017-versetztes-parken.md)) |
| `disabled` | Behindertenparkplatz (`designated`, `private`) |
| `fee`, `fee_conditional`, `access`, `zone`, `maxstay`, `restriction`, `restriction_conditional`, `access_conditional`, `maxstay_conditional` | Regeln, unverändert aus OSM; hier stehen auch die Zeiten |

Die Klassen entstehen aus den OSM-Tags ([ADR 0014](adr/0014-parkregeln.md)). Fehlt ein Tag, wird nichts
angenommen, außer dass Parken an der Straße ohne `access` öffentlich ist.

| `management` | Bedingung |
|---|---|
| `free` | `fee=no`, keine Parkzone |
| `paid` | Gebühr, keine Parkzone |
| `mixed` | Gebühr und Parkzone: Parkschein oder Bewohnerausweis |
| `residents` | Parkzone, nur für Bewohner, ohne Gebühr |
| `unknown` | Gebühr nicht erfasst oder nur eine Parkzone bekannt |

| `restrictions`, `restrictions_temporary` | Bedeutung |
|---|---|
| `loading`, `charging` | Ladezone, Laden von Elektrofahrzeugen |
| `disabled`, `disabled_private` | Behindertenparkplatz, allgemein oder für eine Person |
| `taxi`, `car_sharing` | nur Taxis, nur Carsharing |
| `time_limited` | Höchstparkdauer |
| `vehicle_restriction` | nur bestimmte Fahrzeuge, zum Beispiel Pkw |
| `access_restriction` | nur bestimmte Nutzer, soweit keine andere Klasse es genauer sagt |
| `no_parking`, `no_standing`, `no_stopping` | Halteverbote |

Plätze mit Einschränkung zählen in `capacity` mit. So lassen sie sich herausrechnen, hier die dauerhaft für
Carsharing reservierten ([ADR 0019](adr/0019-carsharing.md)):

```sql
select sum(capacity) from api.segment
where not 'car_sharing' = any(restrictions);
```

| `access_type` | Bedeutung |
|---|---|
| `public` | öffentlich, auch wenn nur bestimmte Fahrzeuge parken dürfen |
| `customers`, `residents`, `employees`, `commercial` | Kunden, Bewohner, Mitarbeitende, Gewerbe |
| `private` | privat ohne genauere Angabe |
| `other` | alles andere, auch ein privater Betreiber ohne Angabe zum Zugang |

## api.space
Ein Punkt je Stellplatz mit `segment_id`, den Angaben `way_id`, `side`, `position` und `orientation` seines
Segments und `angle_deg` (Fahrzeugrichtung, 0 = Norden, im
Uhrzeigersinn). Ihre Anzahl entspricht immer der Summe von `api.segment.capacity`.

## api.parking_lot
Parkplätze, Garagen, Parkhäuser und einzelne Stellplätze abseits der Straße, je OSM-Objekt eine Zeile
([ADR 0015](adr/0015-parkplaetze.md)). `geom` ist eine Fläche oder ein Punkt. Die Zahlen kommen zu
`api.segment` hinzu, nichts zählt doppelt. **Die meisten Kapazitäten sind geschätzt und viele Plätze privat**,
deshalb vor dem Summieren nach `capacity_source` und `access_type` filtern.

| Spalte | Bedeutung |
|---|---|
| `osm_type`, `osm_id` | OSM-Objekt (`N`, `W`, `R`) |
| `kind` | `surface`, `garage`, `carport`, `multi_storey`, `underground`, `rooftop` oder `space` (einzelner Stellplatz) |
| `name`, `operator_type`, `levels` | Angaben aus OSM; Etagen des Gebäudes |
| `area_m2` | Grundfläche, bei Punkten 0 |
| `capacity` | Stellplätze; leer bei Punkten ohne Kapazitäts-Tag |
| `capacity_source` | `tag` (aus OSM), `spaces` (eingezeichnete Stellplätze gezählt) oder `estimated` (aus der Fläche) |
| `management`, `restrictions`, `restrictions_temporary`, `access_type` | Klassen wie in `api.segment`; ohne `access` ist `access_type` hier `other`, nicht `public` |
| `disabled`, `fee`, `fee_conditional`, `access`, `zone`, `maxstay`, `restriction`, `restriction_conditional`, `access_conditional`, `maxstay_conditional` | wie in `api.segment` |

## api.parking_entrance
Einfahrten von Tiefgaragen und Parkhäusern als Punkt. `kind` hat die Werte aus `api.parking_lot` und ist
leer, wenn die Art nicht erfasst ist. `capacity_tagged` ist die Kapazität laut OSM. Sie zählt nirgends mit,
weil mehrere Einfahrten zur selben Garage gehören können. `access` und `access_type` wie oben.

## api.kerb_line
Vollständige Bordsteinlinie jeder Straßenseite, auch ohne Parken. `status`:

| Wert | Bedeutung |
|---|---|
| `parking` | Parken ist erfasst, Details in `api.segment` |
| `no_parking` | Parken ist verboten oder nicht möglich |
| `separate` | Parkfläche ist als eigenes Objekt erfasst, siehe `area_id` in `api.segment` |
| `unknown` | in OSM nicht erfasst |
| `not_expected` | Fußgängerzone ohne Parktags, dort sind keine Angaben zu erwarten ([ADR 0018](adr/0018-fussgaengerzonen.md)) |

| Spalte | Bedeutung |
|---|---|
| `offset_m` | Abstand des Bordsteins von der OSM-Linie |
| `length_m` | Länge der Bordsteinlinie |
| `capacity_tagged` | Kapazität der ganzen Seite laut OSM, sonst leer |
| `way_id`, `side`, `highway`, `name`, `surface`, `operator_type`, `width_m`, `position`, `orientation` | wie in `api.segment` |
| `fee`, `fee_conditional`, `access`, `zone`, `maxstay`, `restriction`, `restriction_conditional` | wie in `api.segment` |

## api.region
Angelegte Regionen mit `name`, `source` (Herkunft der Grenze) und `geom`. Objekte einer Region findet
man über die Lage. Das Ergebnis reicht etwas über die Grenze hinaus, siehe
[Architektur](architektur.md#regionen-und-kacheln).

## api.tag_issue
Auffällige Tags für die Datenpflege. `osm_type` und `osm_id` nennen das Objekt, `side` ist bei
Parkflächen leer. `detail` erklärt den Befund als Text, `code` steht für seine Art:

| Code | Bedeutung |
|---|---|
| `side_and_both` | `parking:left/right` widerspricht `parking:both`; die Seite gilt |
| `orientation_assumed` | Ausrichtung fehlt, `parallel` angenommen |
| `orientation_unusable` | Ausrichtung fehlt oder ist unbekannt, keine Schätzung |
| `capacity_unusable` | Kapazität ist keine Zahl |
| `stop_without_side` | Haltestelle auf der Straßenlinie ohne Bahnsteig, die Straßenseite ist unbekannt |
| `lane_too_narrow` | Beidseitiges Parken lässt laut `width` weniger als 2,5 m Fahrgasse frei. Vielleicht fehlt `parking:both:staggered=yes`, oder die Breite stimmt nicht |
| `car_sharing_without_space` | Carsharing-Station am Parkstreifen, aber kein Platz mit `car_sharing=designated` in der Nähe |
| `area_without_road` | Keine Straße im Umkreis der Parkfläche, sie wird nicht verarbeitet |
