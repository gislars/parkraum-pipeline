# 0013: Gleiche Streifen über mehrere Ways gemeinsam zählen

Status: angenommen, Dezember 2026

## Kontext
In OSM endet ein Way, sobald sich eine Eigenschaft der Straße ändert, auch wenn der Parkstreifen unverändert
weiterläuft. Wird jeder Way für sich abgerundet, geht an der Grenze oft ein Stellplatz verloren
([#66](https://github.com/osmberlin/osm-parking-processing/issues/66)). Die alte Pipeline verschmolz gleiche
Streifen je Straßenname zu einer Linie. Diese gehörte dann zu mehreren Ways.

## Entscheidung
- **Gemeinsam zählen:** Die Längen verbundener Streifen werden addiert, erst dann wird nach
  [ADR 0006](0006-kapazitaet.md) abgerundet. Jedes Fahrzeug zählt zu dem Way, in dem seine Mitte liegt.
- **Ein Segment je Way:** So bleiben `way_id`, IDs und Angaben der Straße eindeutig.
- **Verbunden** sind Streifen, die beide bis zur Way-Grenze reichen, geradeaus weiterlaufen und in
  Ausrichtung, Position und allen Regeln (Gebühr, Zugang, Zone, Höchstdauer, Beschränkung) übereinstimmen.
  Name, Belag und Breite der Straße dürfen abweichen, die Zeichenrichtung auch.
- **Nicht verbunden** werden Streifen mit erfasster Kapazität und Parkflächen.
- **Kurze Reststücke** an der Grenze bleiben erhalten, wenn der ganze Streifen lang genug ist.
- **Eigene Fortsetzung:** Der Way, der geradeaus weiterführt, gilt nicht als kreuzende Straße. Er sperrte
  bisher gegenüber von Einmündungen ein kleines Stück. Das ergänzt [ADR 0007](0007-kreuzungen.md).

## Folgen
Seit [ADR 0014](0014-parkregeln.md) müssen auch die Klassen der Parkregeln übereinstimmen.

In Berlin (Dezember 2026) kommen 6.531 Stellplätze hinzu (0,6 %), insgesamt sind es 1.182.311. Die Kapazität
eines Segments kann um etwa eins von seiner eigenen Länge abweichen.

Verbundene Streifen können länger sein als `context_m`. `meta.strip_chain` sucht deshalb alle beteiligten
Ways, beim Rechnen und bei Änderungen. An der Grenze zweier UTM-Zonen (in Deutschland bei 12° Ost) misst
jede Seite in ihrer Zone; dort kann die Summe eines Streifens selten um einen Stellplatz abweichen.
