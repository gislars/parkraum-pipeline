# Architektur

```mermaid
flowchart LR
    pbf[OSM-Datei] -->|import| osm[(osm)]
    diff[OSM-Änderungen] -->|update| osm
    osm -->|geänderte Kacheln| cell[(meta.cell<br>Warteschlange)]
    region[meta.region] -->|neue Kacheln| cell
    cell -->|SQL-Stufen und Prüfungen| core[(core)]
    toml[parameters.toml] --> core
    core --> api[(api)]
    core --> processing[(processing)]
    api --> export[GeoPackage / GeoJSON<br>Statistik als Excel / CSV]
    api --> services[Kacheln und API]
    processing --> services
    services --> web[Webserver<br>Karte, API, Downloads]
    export --> web
```

| Schema | Inhalt | Stabil? |
|---|---|---|
| `osm` | OSM-Bestand: ausgewertete Rohdaten und die Zwischentabellen von osm2pgsql (`planet_osm_*`), EPSG:3857 | intern |
| `core` | Veröffentlichtes Ergebnis, EPSG:4326 | intern |
| `api` | Öffentliche Views (EPSG:4326) | ja |
| `processing` | Alte Schnittstelle von vts.mapwebbing.eu, siehe [ADR 0021](adr/0021-webserver.md) | ja, bis alle Abnehmer `api` nutzen |
| `meta` | Regionen, Warteschlange, Läufe, Laufzeiten und Verlauf der Erfassung | intern |

Warum so gebaut wurde, steht in [ADR 0010](adr/0010-regionen.md).

## Regionen und Kacheln

Es gibt einen gemeinsamen OSM-Bestand. Eine Region ist nur eine Grenze darin und braucht keinen eigenen
Import. Überlappen sich Regionen, wird trotzdem nur einmal gerechnet. Die Grenze ist eine Kopie: Ändert
sie sich in OSM, muss die Region entfernt und neu angelegt werden.

Gerechnet wird in Kacheln der Zoomstufe 15. Jede Straße und jede Parkfläche gehört zu genau einer Kachel,
nämlich zu der, in der ihr erster Punkt liegt. Ragt eine Straße in die Region, wird deshalb auch ihre
Kachel außerhalb der Grenze berechnet.

Nachbarn beeinflussen sich, zum Beispiel an Kreuzungen. Beim Rechnen kommen darum anliegende Objekte dazu,
bei Parkstreifen alle Straßen im Umkreis von `context_m`, denn Kreuzungen wirken auch über kurze, geteilte
Ways hinweg. Bei einer Änderung wird alles in diesem Umkreis neu berechnet. Der Wert in `parameters.toml` muss
größer sein als alle anderen Reichweiten dort.

Weiter wirken nur gleiche Parkstreifen über mehrere Ways, denn sie werden gemeinsam gezählt. Alle Ways eines
solchen Streifens kommen beim Rechnen dazu und werden bei einer Änderung zusammen neu berechnet, siehe
[ADR 0013](adr/0013-verbundene-streifen.md).

## Warteschlange

`parkraum update` spielt Änderungen in den Bestand ein, osm2pgsql meldet die betroffenen Kacheln.
`parkraum process` arbeitet die wartenden Kacheln in `meta.cell` ab, `parkraum follow` macht beides
fortlaufend. Änderungen kommen vor neuen Regionen, eine große neue Region hält sie also nicht auf.
Mehrere Stapel laufen mit `--jobs` gleichzeitig. Bei `parkraum downloads` schreibt `--jobs` mehrere Regionen
gleichzeitig, `follow` nutzt den Wert für beides.

Vollständig neu gerechnet wird nach einem Import, mit `process --all` und automatisch in zwei Fällen:

| Geändert | Folge |
|---|---|
| Parameter oder SQL-Stufen | Das alte Ergebnis bleibt stehen und wird Stapel für Stapel ersetzt |
| Tabellen oder Views (`core.sql`) | Das Ergebnis wird geleert und ist bis zum Ende der Berechnung unvollständig |

Zum Leeren braucht `process` die Tabellen kurz für sich allein. Liest gerade jemand lange, etwa ein Export, lässt es neue
Leser vor und versucht es knapp zwei Minuten lang immer wieder. Danach bricht es ab, das alte Ergebnis bleibt stehen.

Ändern sich die Regeln zum Einlesen (`src/parkraum/lua/`), passt der OSM-Bestand nicht mehr. `process`,
`update` und das Ändern von Regionen brechen dann ab und verlangen einen neuen Import. Regionen und das alte Ergebnis bleiben stehen.

## Stufen

Sie laufen je Stapel Kacheln in temporären Tabellen und in der passenden UTM-Zone.

1. `000_input`: Straßen, Parkflächen, Parkplätze, Haltestellen, Hindernisse, Carsharing-Stationen und
   Ladesäulen der Kacheln mit ihrem Umfeld
2. `010_road`: Straßen mit gemessener oder angenommener Breite und dem Platz, den Parken auf der Fahrbahn belegt
3. `020_kerb_line`: linke und rechte Bordsteinlinie je Straße
4. `030_carriageway_split`: gerader Bordstein, wo sich eine Straße in zwei Richtungsfahrbahnen teilt
5. `040_strip`: Parkstreifen aus Straßenlinien, Parkflächen und einzelnen Stellplätzen
6. `041_charging`: Stücke der Parkstreifen, die an einer Ladesäule zum Laden reserviert sind
7. `042_junction`: Knoten mit mindestens drei Armen und, wo ein Parkstreifen liegt, die Flächen ihrer Straßen
8. `043_area_direction`: gerade Parkflächen geben ihrem Streifen die Richtung und, wenn sie kaum am Bordstein liegen, die
   Länge vor
9. `044_area_shape`: Tiefe der Parkflächen, dazu Einschnitte und spitze Enden, an denen kein Fahrzeug Platz hat
10. `045_stop`: Haltestellen mit ihrem Punkt am Bordstein
11. `046_obstacle`: Hindernisse mit der Stelle, die sie am Parkstreifen sperren
12. `047_area_space`: Länge der Parkflächen, Winkel schräger Stellplätze und Platz je Fahrzeug
13. `050_cutout`: gesperrte Flächen mit Grund
14. `060_segment`: verbleibende Parkstreifen mit Kapazität
15. `070_space`: ein Punkt je Stellplatz
16. `080_lot`: Parkplätze, Garagen und einzelne Stellplätze abseits der Straße
17. `090_tag_issue`: Hinweise auf auffällige Tags mit ihrer Lage

## Statistik

`sql/statistics.sql` ist keine Stufe. Es läuft bei jedem Export und mit `parkraum statistics` über das ganze
Ergebnis und füllt `api.statistics`, siehe [ADR 0020](adr/0020-statistik.md). Direkt danach
schreibt `sql/street.sql` das Straßenverzeichnis `api.street`.

## Straßennetz

`sql/network/` ist ebenfalls keine Stufe. `parkraum network` berechnet daraus je Region Straßenabschnitte von Kreuzung
zu Kreuzung mit ihren Stellplätzen, dazu Straßenseiten, Kanten, Knoten und Parkstreifen. Grundlage sind das
veröffentlichte Ergebnis und `osm.road`. `070_check.sql` prüft die Summen und Kennungen, erst danach tauscht
`080_publish.sql` die Tabellen `core.street_section`, `core.street_section_side` und `core.network_*` aus. Vor jedem
Downloads-Lauf und jedem Export einer Region läuft das von selbst. `tools.py` schreibt daraus eine Datei mit allen Ebenen
([ADR 0037](adr/0037-strassennetz.md)). `090_changed_shape.sql` vergleicht alte und neue Zeilen für die Kartenkacheln.

Die Karte liest `api.street_section` als Kacheln und beim Klick die Funktion `api.street_section_details`
(`web/site/streets.mjs`). Die Straßenseite eines Parkstreifens nennt `api.segment_side`. Alle drei sind vorläufig.

Die Zahlen der „Beschriftung“ (`web/site/numbers.mjs`, in der Adresse `zahlen=an`) kommen aus der API statt aus den
Kacheln: Dort sind Objekte am Kachelrand zerteilt und bekämen zwei Zahlen. Lückenhaft erfasste Abschnitte und Objekte
ohne bekannte Anzahl bleiben ohne Zahl. Parkflächen sind in der Zahl der Straße schon enthalten. Die Zahl einer
eingezeichneten Garage steht nur einmal da, an ihr selbst oder, wenn ihre Ebene aus ist, an der Einfahrt.

Ein ausgewähltes Objekt steht in der Adresse als `objekt=<Ebene>/<Kennung>/<Länge>,<Breite>` (`select()` und
`openLinked()` in `web/site/app.mjs`). Stellplätze stehen dort mit der Kennung ihres Parkstreifens, freigehaltene Flächen
ohne: Bei beiden entscheidet die Stelle. Die Linie mit Pfeilen in Zeichenrichtung rechnet `web/site/direction.mjs` aus
`api.kerb_line` zurück, der Way selbst ist nicht öffentlich.

## Verlauf der Erfassung

`meta.history` hält je Gebiet und Tag fest, wie viele Kilometer Straßenseite im heutigen Schema, nur im alten oder gar
nicht erfasst sind. `parkraum history` liest die Vergangenheit aus einer OSM-Historie (`history.py`): osmium schneidet
die Region ohne Nutzerdaten aus, Lua wertet die Tags jeder Fassung aus, `sql/history.sql` summiert. Bei jedem
Downloads-Lauf kommt der heutige Stand aus `sql/history_present.sql` dazu. Die Website liest
`export/<Region>/history.json`. `parkraum history-save` und `history-load` übertragen die Tabelle als CSV
([ADR 0027](adr/0027-verlauf.md)).

## Webserver

`make serve` startet drei Dienste. Erreichbar ist nur `web`, die anderen beiden stehen dahinter:

| Dienst | Aufgabe |
|---|---|
| `web` | nginx: Startseite, Zwischenspeicher für Kacheln, Downloads, alte Adressen |
| `tiles` | pg_tileserv: Vektorkacheln aus `api` und `processing` |
| `features` | pg_featureserv: API nach OGC API Features, nur `api` |

Die beiden letzten baut das Projekt selbst ([ADR 0031](adr/0031-dienste-selbst-bauen.md)).

Kacheln bleiben im Zwischenspeicher, bis sich ihre Daten ändern, höchstens eine Stunde. Beim Veröffentlichen vergleicht
`changed_tiles.sql` alte und neue Zeilen, `map_tiles.sql` macht daraus Kacheln. Kartenkacheln mit Unterschieden
bekommen in `output/downloads/.tile-version` eine neue Kennung (`tile_version.py`), die `web/tiles.js` bei jeder
Anfrage liest. Alle anderen bleiben gültig, auch wenn sie neu berechnet wurden. Neue Statistik betrifft nur die Kacheln
mit Kennzahlen, neue Spalten oder eine entfernte Region betreffen alle. Browser fragen mit der Kennung nach (`ETag`)
und laden nur Geändertes neu. Eine offene Karte zeigt neue Kacheln, sobald sie welche nachlädt
([ADR 0023](adr/0023-kachelspeicher.md)).
Fällt der Kacheldienst aus, liefert der Webserver die gespeicherten Kacheln weiter.

Anfragen begrenzt der Webserver je Besucher und für alle zusammen, sobald ein Reverse Proxy ihm die Adresse der
Besucher nennt. Bekannte Bots bekommen keine Daten (`web/limits.conf`, [ADR 0030](adr/0030-missbrauch.md)).

Nach jedem Lauf schreibt `sql/stamp.sql` den Datenstand als Kommentar an die Views in `processing`. Er erscheint
als `description` in `/processing.parking_segments.json`.

## Wenn etwas schiefgeht

Jeder Stapel ist eine Transaktion. Erst wenn alle Stufen und Prüfungen erfolgreich waren, ersetzt sie das
Ergebnis dieser Kacheln. Bei einem Fehler wird der Stapel halbiert, bis die fehlerhafte Kachel allein
übrig ist. Dort bleibt das alte Ergebnis stehen, die übrigen Kacheln werden veröffentlicht.

`parkraum status` nennt gescheiterte Kacheln, die Meldung steht in `meta.cell.error`. Sie werden erneut
berechnet, sobald sich dort etwas ändert, oder mit `parkraum process --retry`.

Eine Störung der Datenbank, etwa eine volle Platte oder eine abgebrochene Abfrage, gilt nicht als Fehler der
Kachel: Tritt sie auch bei einer einzelnen Kachel auf, bricht der Lauf ab.

Bricht ein Lauf ab, warten die offenen Kacheln weiter. Sperren verhindern zwei gleichzeitige Updates und
einen Import während einer Berechnung.

`parkraum follow` hält jeden Durchgang in `meta.follow` fest. Wann es nach Änderungen fragt, steht in
`schedule.py` ([ADR 0024](adr/0024-taegliche-aenderungen.md)).
`parkraum health` prüft den Zustand (`health.py`), `parkraum monitor` tut das dauerhaft und meldet ihn nach außen
([ADR 0026](adr/0026-monitoring.md)).

`make metrics` ergänzt den Verlauf: Prometheus fragt den Prüfdienst (`metrics.py`), den Webserver (`web/metrics.js`),
den Server und die Antwortzeiten ab, Grafana zeigt sie. Die Einstellungen liegen in `monitoring/`
([ADR 0029](adr/0029-diagramme.md)). Der Webserver zählt auch die Nutzung je Seite, Region und Datei
([ADR 0039](adr/0039-nutzung.md)).

Jeder Lauf vergleicht am Ende die Hinweise mit denen des vorigen (`issue_record.sql`). `meta.issue_open` enthält die
offenen, `meta.issue_change` die Anzahl neuer und erledigter je Region und Art. Beide überstehen eine Neuberechnung.
Nach Import und Update zählt `extent_record.sql` einmal am Tag, wie viele Knoten außerhalb der Regionen liegen
([ADR 0041](adr/0041-dashboards-und-hinweise.md)).
