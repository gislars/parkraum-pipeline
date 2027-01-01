# 0037: Straßennetz mit Parkdaten je Region

Status: angenommen, Dezember 2026. Wo ein Straßenabschnitt endet, ist ersetzt durch [0042](0042-strassenabschnitte.md).

## Kontext
Die Pipeline liefert Parkstreifen und Stellplätze, aber keine Antwort auf „Wie viele Stellplätze hat diese Straße
zwischen zwei Kreuzungen?“. OSM teilt Straßen nach Eigenschaften, nicht nach Kreuzungen. Das Netz soll Planenden eine
erste Grundlage geben, für Anordnungen oder Entwürfe reichen die Daten nicht.

## Entscheidung
- **Straßenabschnitt** ist eine Straße zwischen zwei Kreuzungen, beide Richtungsfahrbahnen zusammen. Er endet auch, wo
  Name, Straßentyp oder Einbahnrichtung wechseln. Darunter liegen seine Seiten und die Kanten eines Netzes, in dem die
  Fahrbahnen getrennt sind.
- **Kreuzungsstücke:** Stücke ohne Stellplätze unter `network_connector_m` gehören zur Kreuzung, bis
  `network_junction_m` auch solche, deren Enden schon zu derselben Kreuzung gehören. Sie bleiben im Netz, sind aber
  keine Abschnitte.
- **Zufahrten** (`highway=service`) bleiben draußen, sie würden Straßen an jeder Einfahrt zerteilen.
- **Als Ganzes je Region** berechnet, auf Abruf wie die Statistik ([ADR 0020](0020-statistik.md)). Abschnitte sind bis
  zu 6 km lang und hängen über Kreuzungen und zweite Fahrbahnen zusammen. Je Kachel müsste jede Änderung alle
  Beteiligten finden.
- **Kennungen** bestehen aus den OSM-Knoten beider Enden und dem Straßennamen. Sie überstehen es, wenn Ways geteilt oder
  umgedreht werden. Verbinden mehrere Stücke dieselben Knoten, kommt ihre Himmelsrichtung dazu.
- **Unabhängig von der Region:** Reicht ein Abschnitt über die Grenze, lädt die Berechnung ihn ganz. Er steht in der
  Region, in der die Mitte seiner längsten Kante liegt.
- **Ein GeoPackage je Region** (`street_network_<Region>.gpkg`) mit allen Ebenen, weil sie über Kennungen
  zusammengehören. Stile für QGIS und die Beschreibung jeder Spalte liegen darin.
- **In API und Kacheln nur `api.street_section`.** Seiten und Streifen als weitere Ebenen hätten dieselben Stellplätze
  noch einmal enthalten und nur dem Fenster der Karte gedient. Das bekommt sie aus der Funktion
  `api.street_section_details`. Überlappen sich Regionen, steht ein Abschnitt nur einmal da. Nach jeder Berechnung
  verlieren nur Kacheln mit geänderten Zeilen ihre Gültigkeit ([ADR 0023](0023-kachelspeicher.md)).
- **Karte:** Die Ansicht „Stellplätze je Straße“ ersetzt die Parkstreifen, die Voreinstellung bleiben sie. Klassen und
  Breiten stehen in `web/site/density.mjs`, ein Test hält die QGIS-Stile gleich.
- **Namen und Spalten sind vorläufig**, in Download, API und Kacheln, bis Planende sie erprobt haben. So lange dürfen sie
  sich ohne eigenes ADR ändern, abweichend von [ADR 0021](0021-webserver.md).
- **OSM-Fehler bleiben sichtbar.** Das Netz gleicht nichts aus, dafür gibt es `api.tag_issue`.

## Folgen
- Das Netz wird bei jedem Downloads-Lauf ganz neu berechnet. Auch für eine Region wie Berlin dauert das nur rund eine
  Minute (Dezember 2026), Änderungen einzeln nachzuführen wäre viel aufwendiger.
- Fast alle Stellplätze liegen an Straßen im Netz, die übrigen meist an Zufahrten. Die Beschreibung der Datei nennt beide
  Zahlen.
- Der Ortsteil Neukölln ergibt für sich dieselben Abschnitte, Kennungen und Summen wie als Teil von Berlin, ebenso der
  Bezirk Altona als Teil von Hamburg.
- Autobahnen und Schnellstraßen fehlen, `osm.road` enthält sie nicht.
- Das Netz ist so alt wie der letzte Downloads-Lauf, der Zeitpunkt steht in `calculated_at`.
- Eine Kennung ändert sich, wenn jemand den Knoten einer Kreuzung ersetzt oder die Straße umbenennt. Wer eigene Daten
  daran hängt, braucht dann die Koordinaten beider Kreuzungen, sie stehen dabei.
- Eine Region wird in einer UTM-Zone gerechnet. Reicht sie in die nächste, weichen Längen dort leicht ab.

Verworfen: Fortschreiben je Kachel (siehe oben) und eine eigene Datei je Ebene.
