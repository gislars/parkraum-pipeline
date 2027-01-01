# 0041: Dashboards nach Thema und ein Verlauf der Hinweise

Status: angenommen, Januar 2027. Ergänzt [0029](0029-diagramme.md).

## Kontext
Ein Dashboard mischte Website, Pipeline, Datenbank und Server. Nicht zu sehen war, ob das Ergebnis noch stimmt, welcher
Schritt eines Durchgangs lange dauert, welche Abfragen die Datenbank belasten und ob Mapper die Hinweise abarbeiten.

## Entscheidung
- **Ein Dashboard je Thema:** Parkraum (Website und Pipeline), Ergebnis und Hinweise, PostgreSQL, Server, Nutzung.
- **Stellplätze im Vergleich zum Vortag:** Ein Sprung zeigt Fehler in OSM oder in den Regeln, die jede einzelne Prüfung
  bestehen.
- **Verlauf der Hinweise in der Datenbank:** Jeder Lauf vergleicht `core.tag_issue` mit der letzten Aufnahme
  (`meta.issue_open`) und hält neue und erledigte Hinweise in `meta.issue_change` fest. Derselbe Hinweis ist er, solange
  Objekt, Straßenseite und Art gleich bleiben.
- **Änderungen in OSM getrennt von eigenen:** Neue Regeln, neue Regionen und die erste Aufnahme zählen als `rules`.
  Gemerkt wird das je Kachel, auch für solche, die erst später gelingen. Sonst sähe eine neue Version aus wie viel Arbeit von Mappern.
- **Wartende und gescheiterte Kacheln** bleiben beim Vergleich außen vor, bis sie berechnet sind.
- **Region „Alle“** zählt jeden Hinweis einmal, denn Regionen können sich überlappen. Hinweise außerhalb der Grenzen,
  aber in einer berechneten Kachel, zählen nicht.
- **`pg_stat_statements`** misst die Rechenzeit je Abfrage, mit `track=all` auch die in `create table … as`, denn so
  rechnen die Stufen. Abfragen in Funktionen zählen dadurch auch einzeln. Dort nennt PostgreSQL nur den Text der
  ganzen Datei, deshalb zählen Einträge mit gleichem Anfang zusammen. Befehle wie `analyze` und `create index` fehlen.
  Werte ersetzt PostgreSQL durch Platzhalter, bei Befehlen wie `alter role` aber nicht. Mit `track_utility=off` kommen deshalb keine Passwörter in die Liste.
- **Lage der OSM-Daten:** Die täglichen Änderungen gelten für ganz Deutschland, auch wenn nur ein Ausschnitt importiert
  ist. Einmal am Tag zählt `meta.raw_extent` die Knoten in den Regionen, bis 5 km davor und weiter weg, in Feldern von
  0,01 Grad. Die erste Messung nach einem Import oder einer Änderung an den Regionen ist der Vergleich. Zu sehen ist
  damit, wann ein neuer Import aus einem frischen Ausschnitt lohnt.
- **Weitere Messwerte der Datenbank** fragt der Prüfdienst selbst ab, nur für die 15 größten Tabellen und die 15
  aufwendigsten Abfragen.

## Folgen
- Der Prüfdienst darf zusätzlich `core.statistics`, `meta.region` und den Verlauf der Hinweise lesen.
- `pg_stat_statements` braucht einmal einen Neustart der Datenbank. Ohne ihn fehlt nur die Liste der Abfragen.
- „Erledigt“ heißt: Der Hinweis besteht nach einer Änderung in OSM nicht mehr. Ob jemand unserem Hinweis gefolgt ist, ist
  nicht zu erkennen.
- Bei der ersten Aufnahme einer Kachel nach neuen Regeln oder Regionen zählen auch Änderungen aus OSM als `rules`.
- Scheitert die Aufnahme, bleibt das Ergebnis veröffentlicht, und der nächste Lauf holt den Vergleich nach.
- Der Verlauf beginnt mit dem ersten Lauf. Die Datenbank behält ihn dauerhaft, Grafana zeigt 90 Tage.

- Nur Knoten haben eine eigene Lage. Der Speicher außerhalb ist deshalb aus ihrem Anteil berechnet, nicht gemessen.

## Verworfen
- **Daten außerhalb beim Update wegfiltern oder einzeln löschen:** Geänderte Ways nennen nur ihre Knoten. Fehlt einer,
  entstehen Lücken in der Geometrie. Ein neuer Import räumt sicher auf.
- **Fertige Dashboards:** „Node Exporter Full“ hat 124 Panels und zeigt bei uns nur das Netzwerk des Containers. Die
  geprüften für PostgreSQL brauchen einen weiteren Exporter, sind veraltet oder haben über 150 Panels.
- **Neue und erledigte Hinweise aus der Anzahl ableiten:** Kommen zehn dazu und fallen zehn weg, bliebe die Kurve gleich.
