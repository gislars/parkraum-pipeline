# Datenmodell

Alle Geometrien in `api` sind EPSG:4326, Längen in Metern. Dieselben Namen gelten in der API und in den Kacheln
von `make serve`. Das Schema `processing` ist nur für alte Anwendungen da
([Migration](migration.md#alte-schnittstelle)).
Wie die Zahlen entstehen, erklärt die [Methodik](methodik.md).

## IDs
IDs bleiben über alle Läufe gleich, solange das OSM-Objekt besteht:

| ID | Bildung |
|---|---|
| `kerb_line.id` | `way_id` · 2, rechts + 1 |
| Streifen | OSM-ID · 8 + Art: Way links 0, rechts 1; Fläche 2, zweite Reihe 3; Relation 4 und 5; Punkt 6 |
| `segment.id` | Streifen · 1000 + Abschnitt in Zeichenrichtung |
| `space.id` | `segment.id` · 10000 + laufende Nummer |
| `parking_area.id` | OSM-ID · 4 + Art |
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
| `kerb_line_id` | Bordsteinlinie in `api.kerb_line`, an der der Streifen liegt. Sie fehlt dort bei Parkflächen an Zufahrten ohne Parktags und manchmal am Rand einer Region, wenn die Straße außerhalb beginnt. Zum Verknüpfen deshalb `left join` verwenden |
| `way_id`, `side` | OSM-Way und Straßenseite in Zeichenrichtung (`left`, `right`) |
| `area_id` | OSM-ID der separat erfassten Parkfläche (negativ bei Relationen), sonst leer |
| `node_id` | OSM-ID des Stellplatzes, wenn er als Punkt erfasst ist ([ADR 0016](adr/0016-einzelne-stellplaetze.md)), oder der Ladesäule, aus der die Plätze abgeleitet sind ([ADR 0022](adr/0022-ladesaeulen.md)), sonst leer |
| `highway`, `name`, `surface`, `width_m` | Angaben der Straße; Breite getaggt oder angenommen |
| `operator_type` | Art des Betreibers (`operator:type`) der Parkfläche oder des einzelnen Stellplatzes, ohne Angabe dort die der Straße |
| `position` | Wo geparkt wird, siehe unten |
| `orientation` | `parallel`, `diagonal`, `perpendicular` oder leer. Fehlt das Tag, ist es eine Annahme ([ADR 0043](adr/0043-fehlende-ausrichtung.md)) |
| `length_m` | Länge des Streifens in diesem Way |
| `capacity` | Stellplätze; leer, wenn die Ausrichtung und ein Kapazitäts-Tag fehlen |
| `capacity_source` | `tag` (aus OSM verteilt), `tag_estimated` (Schätzung eines Mappers aus OSM, `est_capacity`) oder `estimated` (berechnet) |
| `management` | Bewirtschaftung, siehe unten |
| `restrictions` | Dauerhafte Einschränkungen als Liste, leer ohne Einschränkung |
| `restrictions_temporary` | Einschränkungen, die nur zu bestimmten Zeiten gelten, mit denselben Werten |
| `access_type` | Für wen der Parkplatz gedacht ist, siehe unten |
| `is_staggered` | In schmalen Straßen wird mal links, mal rechts geparkt; `capacity` ist schon halbiert ([ADR 0017](adr/0017-versetztes-parken.md)) |
| `is_remnant` | Reststück, auf das kein Fahrzeug passt (`capacity` ist 0) und das an kein anderes Segment derselben Kachel grenzt. Die Karte zeigt es nicht |
| `lane_width_m` | Freie Fahrgasse der Straße neben den Parkstreifen, aus derselben Breite wie `width_m` |
| `parking_rule` | Wie `management`, aber `reserved` für Plätze, die nicht allen offenstehen; siehe unten |
| `disabled` | Behindertenparkplatz (`designated`, `private`) |
| `fee`, `fee_conditional`, `access`, `zone`, `maxstay`, `restriction`, `restriction_conditional`, `access_conditional`, `maxstay_conditional` | Regeln, unverändert aus OSM; hier stehen auch die Zeiten |

| `position` | Bedeutung |
|---|---|
| `lane` | auf der Fahrbahn |
| `street_side` | in einer Parkbucht |
| `half_on_kerb` | halb auf dem Gehweg |
| `on_kerb` | ganz auf dem Gehweg |
| `shoulder` | auf dem Seitenstreifen |
| andere, zum Beispiel `yes` | nur bei Parken als Tag der Straße: Wert unverändert aus OSM |

Die Klassen der Parkregeln entstehen aus den OSM-Tags ([ADR 0014](adr/0014-parkregeln.md)). Fehlt ein Tag, wird nichts
angenommen, außer dass Parken an der Straße ohne `access` öffentlich ist.

| `management` | Bedingung |
|---|---|
| `free` | `fee=no`, keine Parkzone |
| `paid` | Gebühr, keine Parkzone |
| `mixed` | Gebühr und Parkzone: Parkschein oder Bewohnerausweis |
| `residents` | Parkzone, nur für Bewohner, ohne Gebühr |
| `unknown` | Gebühr nicht erfasst oder nur eine Parkzone bekannt, auch zusammen mit `fee=no` |

| `restrictions`, `restrictions_temporary` | Bedeutung |
|---|---|
| `loading`, `charging` | Ladezone, Laden von Elektrofahrzeugen |
| `disabled`, `disabled_private` | Behindertenparkplatz, allgemein oder für eine Person |
| `taxi`, `car_sharing` | nur Taxis, nur Carsharing |
| `time_limited` | Höchstparkdauer |
| `vehicle_restriction` | nur bestimmte Fahrzeuge, zum Beispiel Pkw |
| `access_restriction` | nur bestimmte Nutzer, soweit keine andere Klasse es genauer sagt. Dauerhaft auch zusammen mit `vehicle_restriction`, wenn der Platz nicht für Pkw freigegeben ist, zum Beispiel nur für Einsatzfahrzeuge, und mit `time_limited`, zum Beispiel auf Kundenparkplätzen |
| `no_parking`, `no_standing`, `no_stopping` | Halteverbote |

`management` sagt nur etwas über Gebühr und Parkzone: Ein Ladeplatz mit `fee=no` ist `free`. Wer wissen will, wo alle
kostenlos parken dürfen, nimmt `parking_rule = 'free'`. Dort ist jeder Platz mit einer dauerhaften Einschränkung
`reserved`, außer bei einer Höchstparkdauer (`time_limited`) oder nur bestimmten Fahrzeugarten wie Pkw
(`vehicle_restriction`). Sind Pkw nicht darunter, ist er `reserved`.

`charging` kann auch von einer Ladesäule neben dem Parkstreifen stammen, wenn dort keine Ladeplätze erfasst sind.
Solche Segmente nennen die Säule in `node_id`, bei mehreren dicht beieinander nur eine ([ADR 0022](adr/0022-ladesaeulen.md)).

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

## api.parking_area
Separat erfasste Parkflächen und einzelne Stellplätze an der Straße in ihrer Form aus OSM. Sie zeigen, wo die
Fläche liegt; gezählt wird in `api.segment`. **Nicht zu dessen Kapazität addieren**, es sind dieselben Plätze.

| Spalte | Bedeutung |
|---|---|
| `osm_type`, `osm_id` | OSM-Objekt (`N`, `W`, `R`) |
| `capacity`, `capacity_source` | Summe der Segmente dieser Fläche; leer bei Punkten, wenn keine Straße in der Nähe liegt und wenn eine andere Fläche an derselben Stelle zählt |
| `position`, `orientation` | wie in `api.segment` |
| `management`, `restrictions`, `restrictions_temporary`, `access_type` | Klassen wie in `api.segment` |
| `disabled`, `fee`, `fee_conditional`, `access`, `zone`, `maxstay`, `restriction`, `restriction_conditional`, `access_conditional`, `maxstay_conditional` | wie in `api.segment` |

## api.parking_lot
Parkplätze, Garagen, Parkhäuser und einzelne Stellplätze abseits der Straße, je OSM-Objekt eine Zeile
([ADR 0015](adr/0015-parkplaetze.md)). `geom` ist eine Fläche oder ein Punkt. Die Zahlen kommen zu
`api.segment` hinzu, nichts zählt doppelt. **Die meisten Kapazitäten sind berechnet und viele Plätze privat**,
deshalb vor dem Summieren nach `capacity_source` und `access_type` filtern.

| Spalte | Bedeutung |
|---|---|
| `osm_type`, `osm_id` | OSM-Objekt (`N`, `W`, `R`) |
| `kind` | `surface`, `garage`, `carport`, `multi_storey`, `underground`, `rooftop` oder `space` (einzelner Stellplatz) |
| `name`, `operator_type`, `levels` | Angaben aus OSM; Etagen des Gebäudes |
| `area_m2` | Grundfläche, bei Punkten 0 |
| `capacity` | Stellplätze; leer bei Punkten ohne Kapazitäts-Tag |
| `capacity_source` | `tag` (aus OSM), `spaces` (eingezeichnete Stellplätze gezählt), `tag_estimated` (Schätzung eines Mappers aus OSM, `est_capacity`) oder `estimated` (aus der Fläche) |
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
| `way_id`, `side`, `highway`, `name`, `surface`, `width_m`, `orientation` | wie in `api.segment` |
| `operator_type` | Art des Betreibers der Straße |
| `position` | wie in `api.segment`, dazu `no` (kein Parken) und `separate` (eigenes Objekt); leer, wenn nicht erfasst |
| `fee`, `fee_conditional`, `access`, `zone`, `maxstay`, `restriction`, `restriction_conditional` | wie in `api.segment` |

## api.cutout
Stellen, die beim Berechnen aus den Parkstreifen ausgestanzt werden, zum Prüfen des Ergebnisses. Jede Fläche ist ein
2 m breites Band auf dem Streifen und genau so lang wie das Stück, das dort abgeht. Gelten mehrere Gründe für
dieselbe Stelle, liegen ihre Flächen übereinander.

| Spalte | Bedeutung |
|---|---|
| `reason` | Grund, siehe unten |
| `kind` | genauere Art bei `obstacle`, `stop`, `turning` und `area_shape`, zum Beispiel `tree` oder `bus`, sonst leer |
| `streets` | Straße, deren Parkstreifen hier gesperrt ist, auch mehrere; leer, wenn sie keinen Namen hat |

| Grund | Bedeutung |
|---|---|
| `junction` | Kreuzung oder Einmündung |
| `driveway` | Zufahrt, auch Feldweg, Feuerwehrzufahrt oder Gehweg mit Freigabe für Kfz |
| `crossing` | Querung oder Ampel |
| `stop` | Haltestelle |
| `turning` | Wendekreis oder Wendeschleife |
| `obstacle` | Hindernis am Bordstein |
| `parking_area` | separat erfasste Parkfläche, dort gilt sie statt des Streifens |
| `area_shape` | Form der Parkfläche: Einschnitt (`notch`) oder spitzes Ende (`pointed_end`), dort hat kein Fahrzeug Platz ([Parkflächen](parkflaechen.md)) |

## api.statistics
Kennzahlen je Region und je Verwaltungsgebiet, das ganz in einer Region liegt
([ADR 0020](adr/0020-statistik.md)). Stand ist der letzte Export oder Aufruf von `make statistics`. Gebiete
überlappen sich, zum Beispiel Bezirk und Ortsteil: nur innerhalb einer Ebene summieren.

**Eine Kapazität nie ohne `coverage_percent` weitergeben.** Wo wenig erfasst ist, ist auch die Zahl klein.

Die Beschreibung jeder Spalte steht auch in der API, in `statistics.xlsx` auf dem Blatt „Erläuterung“ und für CSV
in `QUELLE.txt`. Sie kommt aus `core.sql`.

| Spalte | Bedeutung |
|---|---|
| `relation_id` | OSM-Relation der Grenze, leer bei Regionen |
| `name` | Name des Gebiets oder der Region |
| `admin_level` | Verwaltungsebene laut OSM, in Berlin 9 für Bezirke und 10 für Ortsteile; leer bei Regionen |
| `regions` | Regionen, in denen das Gebiet liegt |
| `area_km2` | Fläche |
| `kerb_km` | Länge der Straßenseiten, ohne Autobahnen, Schnellstraßen und Baustellen; Fußgängerzonen und Zufahrten nur mit Parktags |
| `kerb_recorded_km`, `coverage_percent` | davon in OSM mit Angaben zum Parken, als Länge und in Prozent. Auch `separate` zählt dazu, selbst wenn keine Parkfläche zugeordnet ist |
| `parking_km` | Länge der Parkstreifen nach dem Ausstanzen, deshalb kein Anteil von `kerb_km`; versetztes Parken zählt auf beiden Seiten voll |
| `parking_km_without_capacity` | davon ohne berechenbare Kapazität, sie fehlen in `capacity` |
| `capacity` | Stellplätze an der Straße. Private Parkflächen fehlen, private Parkstreifen (`parking:*:access=private`) zählen mit |
| `capacity_estimated` | davon aus der Länge berechnet |
| `capacity_public` | davon mit `access_type` `public` |
| `capacity_free`, `capacity_paid`, `capacity_mixed`, `capacity_residents`, `capacity_management_unknown` | `capacity` nach `management`, zusammen immer gleich |
| `capacity_restricted` | davon mit einer dauerhaften Einschränkung in `restrictions` |
| `capacity_on_kerb` | davon ganz oder halb auf dem Gehweg (`on_kerb`, `half_on_kerb`) |
| `capacity_position_lane`, `capacity_position_street_side`, `capacity_position_half_on_kerb`, `capacity_position_on_kerb`, `capacity_position_shoulder`, `capacity_position_other` | `capacity` nach `position`, zusammen immer gleich; `other` umfasst andere und fehlende Angaben |
| `capacity_orientation_parallel`, `capacity_orientation_diagonal`, `capacity_orientation_perpendicular`, `capacity_orientation_unknown` | `capacity` nach `orientation`, zusammen immer gleich |
| `lot_capacity`, `lot_capacity_public`, `lot_capacity_estimated` | Stellplätze abseits der Straße aus `api.parking_lot`, kommen zu `capacity` hinzu |
| `open_cells` | Kacheln, die noch auf eine Berechnung warten oder gescheitert sind; über 0 ist die Zahl vorläufig |
| `calculated_at` | Zeitpunkt der Berechnung, nicht der Stand der OSM-Daten |
| `is_comparable` | Genug Straßenseiten erfasst, um Gebiete zu vergleichen: ab `statistics_min_coverage` in `parameters.toml`, derzeit 75 %. Die Karte zeichnet andere Gebiete grau |
| `kerb_parking_km`, `kerb_no_parking_km`, `kerb_separate_km`, `kerb_unknown_km` | `kerb_km` nach `status` in `api.kerb_line`, zusammen bis auf Rundung gleich |
| `capacity_disabled`, `capacity_disabled_private` | Dauerhafte Behindertenparkplätze (`disabled` oder `disabled_private` in `restrictions`), davon für eine Person |
| `capacity_loading`, `capacity_charging`, `capacity_car_sharing` | Plätze mit dieser dauerhaften Einschränkung. Ein Platz kann mehrere haben: nicht addieren |
| `capacity_restricted_temporary` | Nur zu bestimmten Zeiten eingeschränkt (`restrictions_temporary`), ohne die Plätze in `capacity_restricted` |
| `capacity_loading_temporary` | Nur zu bestimmten Zeiten Ladezone |
| `capacity_area_m2` | Fläche der Stellplätze: Anzahl mal Fahrzeugabstand mal Streifenbreite je `orientation`, aus `parameters.toml`. Ein berechneter Wert; Plätze ohne Ausrichtung und besondere Maße fehlen darin |
| `osm_timestamp` | Stand der OSM-Daten, leer wenn unbekannt |
| `capacity_rule_free`, `capacity_rule_paid`, `capacity_rule_mixed`, `capacity_rule_residents`, `capacity_rule_reserved`, `capacity_rule_unknown` | `capacity` nach `parking_rule`, zusammen immer gleich |

## api.street
Verzeichnis der Straßen mit Namen, je Gebiet eine Zeile. Es entsteht zusammen mit `api.statistics` und ist
genauso alt. Die ID ist die kleinste `way_id` der Straße in diesem Gebiet.

| Spalte | Bedeutung |
|---|---|
| `name` | Name der Straße |
| `place`, `regions` | kleinstes Gebiet aus `api.statistics`, in dem sie liegt, und dessen Regionen |

`api.search_street(query)` sucht darin, höchstens 100 Treffer mit einem Punkt je Straße. Groß- und
Kleinschreibung, Bindestriche und „Str.“ sind egal, ein Ort darf dabeistehen:
`/api/functions/api.search_street/items.json?query=karl marx str britz`. Hausnummern gibt es nicht.

## Straßennetz
Die Datei `street_network_<Region>.gpkg` der Downloads enthält Straßen von Kreuzung zu Kreuzung mit ihren Stellplätzen
([ADR 0037](adr/0037-strassennetz.md)). Alle Ebenen haben einen Stil für QGIS, die Beschreibung jeder Spalte steht in
der Datei und kommt aus `core.sql`. Über API und Kacheln gibt es nur `api.street_section`, die anderen enthalten dieselben
Stellplätze noch einmal. Stand ist der letzte Downloads-Lauf.

**Vorläufig:** Namen und Spalten des Straßennetzes können sich noch ändern, in Download, API und Kacheln und ohne ADR.
Das gilt, bis Planende sie erprobt haben. Alle anderen Views in `api` bleiben stabil.

**Eine Kapazität nie ohne `coverage_percent` weitergeben.** Zufahrten (`highway=service`) gehören nicht zum Netz. Wie viele
Stellplätze einer Region es enthält, steht in `README.txt`.

- **Nur eine Ebene summieren:** Abschnitte, Seiten, Kanten und Streifen enthalten dieselben Stellplätze.
- **Verknüpfen:** `street_section_id` führt zum Abschnitt, `edge_id` zur Kante, `from_node_id` und `to_node_id` zu den
  Knoten, `segment_id` zu `api.segment`.
- **Kennungen** überstehen es, wenn jemand in OSM Straßen teilt oder umdreht. Sie ändern sich mit dem Namen der Straße oder
  dem Knoten einer Kreuzung. Wer eigene Daten daran hängt, braucht dafür zusätzlich die Koordinaten der Kreuzungen.
- **Grenze der Region:** Ein Abschnitt steht dort, wo seine Mitte liegt. Die Summe weicht deshalb leicht von
  `api.statistics` ab.

### network_edge
Kanten des Straßennetzes, Richtungsfahrbahnen getrennt. Autobahnen und Schnellstraßen fehlen, dort wird nicht geparkt.

| Spalte | Bedeutung |
|---|---|
| `id` | Dauerhafte Kennung aus den OSM-Knoten beider Enden und dem Straßennamen |
| `street_section_id` | Straßenabschnitt, leer bei Kreuzungsstücken |
| `name` | Name der Straße |
| `highway` | Straßentyp aus OSM |
| `from_node_id` | Knoten am Anfang der Linie |
| `to_node_id` | Knoten am Ende der Linie |
| `from_street` | Straßen an der Kreuzung am Anfang |
| `to_street` | Straßen an der Kreuzung am Ende |
| `is_oneway` | Einbahnrichtung, die Linie zeigt dann in Fahrtrichtung |
| `is_dual_carriageway` | Eine von zwei getrennten Richtungsfahrbahnen |
| `is_connector` | Kurzes Stück im Inneren einer Kreuzung, ohne Stellplätze |
| `length_m` | Länge |
| `capacity` | Stellplätze an der Straße |
| `capacity_left` | davon links in Richtung der Linie |
| `capacity_right` | davon rechts in Richtung der Linie |
| `lane_width_min_m` | Schmalste freie Fahrgasse neben Parkstreifen, leer ohne Parkstreifen |
| `way_ids` | OSM-Ways der Kante in Richtung der Linie |

### network_node
Knoten des Straßennetzes.

| Spalte | Bedeutung |
|---|---|
| `id` | OSM-Knoten |
| `junction_id` | Kleinster OSM-Knoten der Kreuzung, gleich für alle ihre Knoten |
| `kind` | junction (Kreuzung), end (Straßenende) oder change (Wechsel von Name, Straßentyp oder Einbahnrichtung) |
| `arms` | Zahl der Straßen, die hier zusammentreffen |

### street_section_side
Straßenseiten der Abschnitte, bei zwei Fahrbahnen je Fahrbahn zwei. Auf der Innenseite enger Schleifen ist die Linie
kürzer als die Seite, es gilt `length_m`.

| Spalte | Bedeutung |
|---|---|
| `id` | Dauerhafte Kennung: Kante und L oder R, gesehen vom Knoten mit der kleineren Nummer |
| `street_section_id` | Straßenabschnitt |
| `edge_id` | Netzkante |
| `side` | Seite in Richtung der Netzkante: left oder right |
| `compass` | Himmelsrichtung, in der die Seite liegt, zum Beispiel NE; leer bei Ringen |
| `is_median` | Seite am Mittelstreifen |
| `from_street` | Straßen am Anfang der Linie, die Straße liegt links von ihr |
| `to_street` | Straßen am Ende der Linie |
| `length_m` | Länge der Netzkante |
| `coverage_percent` | Anteil der Seite mit Angaben zum Parken in Prozent, leer wo keine zu erwarten sind |
| `parking_m` | Länge der Parkstreifen |
| `no_parking_m` | Länge, auf der laut OSM nicht geparkt werden darf |
| `capacity` | Stellplätze an der Straße |
| `capacity_estimated` | davon aus der Länge berechnet |
| `capacity_on_kerb` | davon ganz oder halb auf dem Gehweg |
| `capacity_rule_free` | davon kostenlos |
| `capacity_rule_paid` | davon mit Parkschein |
| `capacity_rule_mixed` | davon mit Parkschein oder Bewohnerausweis |
| `capacity_rule_residents` | davon nur für Bewohner |
| `capacity_rule_reserved` | davon reserviert oder im Halteverbot |
| `capacity_rule_unknown` | davon ohne bekannte Regelung |
| `capacity_unrestricted` | davon jederzeit ohne Einschränkung in OSM |
| `capacity_restricted_temporary` | davon nur zu bestimmten Zeiten eingeschränkt |
| `capacity_loading` | davon dauerhaft Ladezone |
| `capacity_loading_temporary` | davon nur zu bestimmten Zeiten Ladezone |

### network_strip
Parkstreifen, an Kreuzungen geteilt, mit ihrer Lage auf der Netzkante.

| Spalte | Bedeutung |
|---|---|
| `edge_id` | Netzkante |
| `segment_id` | Parkstreifen in api.segment, dort stehen alle Angaben aus OSM |
| `side` | Seite in Richtung der Netzkante: left oder right |
| `start_m` | Beginn auf der Netzkante, gemessen ab ihrem Anfang |
| `end_m` | Ende auf der Netzkante, gemessen ab ihrem Anfang |
| `length_m` | Länge des Streifens in diesem Abschnitt |
| `capacity` | Stellplätze, leer wenn nicht berechenbar |
| `capacity_source`, `position`, `orientation`, `management`, `restrictions`, `restrictions_temporary`, `access_type`, `parking_rule`, `lane_width_m`, `is_remnant` | wie in `api.segment` |

## api.street_section
Straßen von Kreuzung zu Kreuzung, beide Fahrbahnen und Seiten zusammen. Wechselt der Name oder beginnt eine
Fußgängerzone, endet der Abschnitt auch ohne Kreuzung. Teilt sich die Straße nur in zwei Fahrbahnen, geht er weiter, und
deren Stück zählt in `length_m` einmal. `is_dual_carriageway` gilt dann nach dem längeren Teil.
**Nicht zu `api.segment` oder `api.space` addieren**, es sind dieselben Plätze.

| Spalte | Bedeutung |
|---|---|
| `id` | Dauerhafte Kennung aus den OSM-Knoten beider Kreuzungen und dem Straßennamen |
| `name` | Name der Straße |
| `highway` | Straßentyp aus OSM, bei mehreren der mit der größten Länge |
| `from_street` | Straßen an der Kreuzung am Anfang |
| `to_street` | Straßen an der Kreuzung am Ende |
| `from_junction_id` | Kreuzung am Anfang, siehe junction_id der Knoten |
| `to_junction_id` | Kreuzung am Ende, siehe junction_id der Knoten |
| `from_lon`, `from_lat` | Lage der Kreuzung am Anfang, WGS 84 |
| `to_lon`, `to_lat` | Lage der Kreuzung am Ende, WGS 84 |
| `is_dual_carriageway` | Straße mit zwei getrennten Richtungsfahrbahnen |
| `length_m` | Länge, bei zwei Fahrbahnen deren Mittel |
| `coverage_percent` | Anteil der Straßenseiten mit Angaben zum Parken in Prozent, leer wo keine zu erwarten sind |
| `parking_m` | Länge der Parkstreifen auf allen Seiten |
| `capacity_per_100_m` | Stellplätze je 100 m Straße, alle Seiten zusammen |
| `capacity_median` | davon am Mittelstreifen, nur bei zwei Fahrbahnen |
| `capacity` | Stellplätze an der Straße |
| `capacity_estimated` | davon aus der Länge berechnet |
| `capacity_on_kerb` | davon ganz oder halb auf dem Gehweg |
| `capacity_rule_free` | davon kostenlos |
| `capacity_rule_paid` | davon mit Parkschein |
| `capacity_rule_mixed` | davon mit Parkschein oder Bewohnerausweis |
| `capacity_rule_residents` | davon nur für Bewohner |
| `capacity_rule_reserved` | davon reserviert oder im Halteverbot |
| `capacity_rule_unknown` | davon ohne bekannte Regelung |
| `capacity_unrestricted` | davon jederzeit ohne Einschränkung in OSM |
| `capacity_restricted_temporary` | davon nur zu bestimmten Zeiten eingeschränkt |
| `capacity_loading` | davon dauerhaft Ladezone |
| `capacity_loading_temporary` | davon nur zu bestimmten Zeiten Ladezone |
| `is_highway_mixed` | Der Straßentyp wechselt innerhalb des Abschnitts, die Aufteilung steht an den Kanten |

Nur im Download steht zusätzlich `calculated_at`, der Zeitpunkt der Berechnung.

Seiten und Parkstreifen eines Abschnitts mit Regeln und Zeiten liefert
`/api/functions/api.street_section_details/items.json?section_id=…`, ebenfalls vorläufig. `way_ids` nennt dort die
OSM-Ways des Straßenstücks, `coverage_percent` den erfassten Anteil der Straßenseite, `way_id`, `area_id` und
`node_id` die Herkunft des Parkstreifens wie in `api.segment`. `edge_id`, `highway` und `length_m` beschreiben das
Straßenstück, an dem er liegt: `length_m` je `edge_id` nur einmal zählen, bei zwei Fahrbahnen ist es die halbe Länge.

Auf welcher Seite der Straße ein Parkstreifen liegt, nennt `/api/functions/api.segment_side/items.json?segment=…` als
Himmelsrichtung (`compass`), ebenfalls vorläufig. In Bögen, Schleifen und Ringen gilt in beiden Abfragen die Richtung
der Straße am Parkstreifen, eine Seite ohne Parkstreifen hat dort keine. `is_median` steht für den Mittelstreifen.

## api.region
Angelegte Regionen mit `name`, `source` (Herkunft der Grenze) und `geom`. Objekte einer Region findet
man über die Lage. Das Ergebnis reicht etwas über die Grenze hinaus, siehe
[Architektur](architektur.md#regionen-und-kacheln).

## api.tag_issue
Auffällige Tags für die Datenpflege. `osm_type` und `osm_id` nennen das Objekt, `side` ist bei
Parkflächen leer. `geom` ist ein Punkt: auf der gemeinten Straßenseite, sonst mitten auf der Straße oder der Fläche.
Die Karte zeigt die Hinweise als eigene Ebene. Private Parkflächen und andere, die nicht mitzählen, werden nicht
gemeldet. `detail` erklärt den Befund als Text, `code` steht für seine Art:

| Code | Bedeutung |
|---|---|
| `side_and_both` | `parking:left/right` widerspricht `parking:both`; die Seite gilt. Abweichende Gebühren oder andere Zusätze einer Seite sind eine Ausnahme und kein Widerspruch |
| `orientation_assumed` | Ausrichtung fehlt, `parallel` angenommen. An Parkflächen ab 3,5 m Tiefe gilt die Angabe am Way, sonst `perpendicular`, außer auf Mittelstreifen, ab 8,8 m Tiefe und bei Plätzen nur für bestimmte Fahrzeuge ([ADR 0043](adr/0043-fehlende-ausrichtung.md)). Der Hinweis nennt Annahme und Grund. Sie kann falsch sein und gehört nicht ungeprüft in OSM. Nicht gemeldet mit eigener Kapazität oder im Parkverbot, dort ändert sie keine Stellplatzzahl |
| `orientation_unusable` | Ausrichtung fehlt oder ist unbekannt, keine Berechnung |
| `capacity_unusable` | Kapazität ist keine Zahl oder unplausibel hoch (über 500 je Straßenseite oder Parkfläche); die Plätze sind geschätzt |
| `capacity_beyond_length` | Die erfasste Anzahl braucht mehr als das 1,5-Fache der Länge, die Parkfläche oder Straßenseite hat. Anzahl oder Ausrichtung stimmt nicht, oft liegen die Plätze quer statt längs. Gerechnet wird trotzdem mit der erfassten Anzahl. Verglichen wird mit der ganzen Länge ohne freigehaltene Stellen. Nicht gemeldet auf Mittelstreifen, dort stehen oft mehrere Reihen, und bei Plätzen nur für bestimmte Fahrzeuge wie Motorräder |
| `capacity_differs` | Die erfasste Anzahl einer Parkfläche weicht um mindestens 2 von der berechneten ab, und je Platz bleibt weniger oder mehr Länge, als beim Parken vorkommt ([ADR 0040](adr/0040-stellplaetze-der-parkflaechen.md)). Anzahl, Ausrichtung oder Umriss stimmt nicht, bei quer erfassten Flächen wird oft schräg geparkt. Gerechnet wird mit der erfassten Anzahl. Nur gemeldet, wo allein die Form der Fläche die Anzahl bestimmt: nicht mit Zufahrten oder Hindernissen, auf Mittelstreifen, bei mehreren Reihen, Behindertenparkplätzen und Plätzen nur für bestimmte Fahrzeuge |
| `area_too_deep` | Die Parkfläche ist als `parallel` erfasst, aber mindestens 4 m tief. Meist wird dort quer oder schräg geparkt, und es sind mehr Plätze als berechnet. Nicht gemeldet mit eigener Anzahl, auf dem Mittelstreifen, unter 4,9 m Länge (bei Behindertenparkplätzen 7,2 m; dort hätte auch quer nur ein Auto Platz) und bei Plätzen nur für bestimmte Fahrzeuge |
| `area_too_shallow` | Die Parkfläche ist für ihre Ausrichtung viel zu schmal, weniger als 80 % der nötigen Tiefe. Umriss oder Ausrichtung stimmt nicht. Unter 1,4 m wird kein Stellplatz berechnet, darüber ändert sich die Anzahl nicht. Nicht gemeldet bei Plätzen nur für bestimmte Fahrzeuge wie Motorräder, bei Längsparkplätzen mit mindestens einem gezählten Stellplatz und bei einzelnen Stellplätzen, deren lange Seite um mehr als 30° von der Straße weggedreht ist |
| `street_name_mismatch` | `street:name` der Parkfläche nennt eine andere Straße als die daneben. Der Name ist verwechselt, veraltet oder anders geschrieben, er stimmt an der Straße nicht, oder die Fläche gehört doch zur genannten Straße. Straßen ohne Namen werden nicht gemeldet |
| `stop_without_side` | Haltestelle auf der Straßenlinie ohne Bahnsteig bis 20 m, die Straßenseite ist unbekannt. Er fehlt, oder eines von beiden liegt an der falschen Stelle. Nur gemeldet, wo ein Parkstreifen in der Nähe ist |
| `lane_too_narrow` | Beidseitiges Parken, ob längs, schräg oder quer, lässt laut `width` weniger als 2 m Fahrgasse frei. Breite und Parktags widersprechen sich, welche Angabe falsch ist, bleibt offen |
| `parking_beyond_width` | Beidseitiges Parken braucht mehr Platz, als die Fahrbahn laut `width` breit ist. Entweder stimmt die Breite nicht, oder eine Reihe steht nicht auf der Fahrbahn |
| `car_sharing_without_space` | Carsharing-Station am Parkstreifen, aber kein Platz mit `car_sharing=designated` in der Nähe |
| `separate_without_area` | Straßenseite mit `parking=separate`, aber ohne Parkfläche auf dieser Seite. Sie fehlt, oder dort kann man nicht parken, etwa wenn `parking:both` nur für eine Seite stimmt. Liegt auf dieser Seite ein Parkplatz, ist wohl er gemeint, dann gibt es keinen Hinweis. Ebenso bei Stücken unter 20 m, dort ist oft kein Platz zum Parken |
| `parking_on_lot` | `parking:*` an einem Weg auf einem Parkplatz, dessen Stellplätze schon als `capacity` oder einzeln erfasst sind. Sie zählen dadurch meist doppelt, `parking:*` gehört dort entfernt. Einzelne Stellplätze zählen nur, wenn sie neben mindestens der Hälfte der Straßenseite liegen |
| `area_duplicated` | In der Parkfläche liegt mindestens eine weitere zu mindestens der Hälfte ihrer Fläche. Gezählt wird jede Stelle nur einmal: die einzelnen Teile, wenn sie die größere fast ganz abdecken, sonst die jüngere von zwei gleichen oder die ganze Fläche ([ADR 0009](adr/0009-parkflaechen.md)). Entweder ist dieselbe Fläche zweimal erfasst, oder ein Teil mit eigener Regel ist nicht aus der größeren ausgespart. Gemeldet wird die größere |
| `area_beyond_width` | Parkfläche mit `parking=lane`, die laut `width` fast ganz neben der Fahrbahn liegt. Entweder stimmt die Breite nicht, Way und Fläche sind ungenau zueinander gezeichnet, der Way ist an der falschen Stelle geteilt oder die Fläche ist eine Parkbucht (`street_side`). Nicht gemeldet an Wendeplätzen, schräg über einer Kreuzungsecke und wenn ein anderer Weg näher daneben verläuft, denn dort sagt `width` nichts aus. Auch nicht gemeldet, wenn die Fläche mindestens zur Hälfte auf der Fahrbahn läge, sobald der Way als deren Mitte gilt |
| `area_without_road` | Weder Straße noch Zufahrt im Umkreis der Parkfläche, sie wird nicht verarbeitet. Flächen an Feldwegen und anderen nicht ausgewerteten Wegen mit `parking:*=separate` werden auch nicht verarbeitet, aber nicht gemeldet: Sie sind richtig erfasst |
