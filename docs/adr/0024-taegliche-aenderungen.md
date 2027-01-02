# 0024: Tägliche OSM-Änderungen von Geofabrik

Status: angenommen, Dezember 2026, feste Uhrzeiten seit Januar 2027. Ersetzt die Quelle der Diffs aus [0010](0010-regionen.md).

## Kontext
`make follow` holte bisher Minuten-Diffs von openstreetmap.fr. Parkdaten ändern sich langsam, und für Statistik und
Downloads genügt ein Lauf am Tag. Trotzdem fielen rund 1.440 Dateien am Tag an, denn ein längerer Takt
bündelt nur die Abrufe. Nutzungsbedingungen haben wir für den Server nicht gefunden, bei Überlast sperren die
Betreiber IP-Adressen ([Forum, Oktober 2026](https://community.openstreetmap.org/t/replication-via-openstreetmap-fr-returns-http-403/149272)).

## Entscheidung
- **Quelle:** Geofabrik, eine Datei am Tag, auf Deutschland zugeschnitten. Geofabrik
  [empfiehlt](https://blog.geofabrik.de/index.php/2025/09/10/download-responsibly/), große Gebiete täglich über
  Änderungen aktuell zu halten.
- **Takt:** `make follow` läuft einmal am Tag und erneuert dabei auch Statistik und Downloads. Öfter gibt es keine
  neuen Daten.
- **Uhrzeit:** Abfrage um 1:00 Uhr UTC, um 2:30 und 4:00 Uhr nur, wenn die Datei des Tages vorher noch fehlte.
  Eine verspätete Datei vom Vortag wird eingespielt, zählt aber nicht als Erfolg, sonst bliebe der Rückstand bestehen.
- **Streuung:** Jede Abfrage beginnt zufällig bis zu 5 Minuten früher oder später, um den Server nicht immer zur
  selben Sekunde zu treffen.
- **Start:** Ein Neustart rechnet nur, was wartet, und fragt nicht nach. Er verschiebt die Uhrzeit nicht.
- **Höchstens eine Abfrage je Termin:** Der abgefragte Termin steht in `meta.setting`, auch ein Absturz wiederholt ihn
  nicht. Nach einem Stillstand zählt nur der jüngste versäumte Termin. Scheitern Berechnung oder Downloads, folgt
  stündlich ein neuer Versuch ohne Abfrage.
- **Abruf nur mit `osm2pgsql-replication`:** Die `robots.txt` von Geofabrik erlaubt die Dateien der Bibliothek pyosmium,
  die es dafür nutzt, anderen Programmen nicht. Nach einem Update von osm2pgsql ist das neu zu prüfen.

## Folgen
- Eine Änderung in OSM erscheint meist in der nächsten oder übernächsten Nacht. Erscheint die Datei erst nach der
  letzten Abfrage, dauert es einen Tag länger.
- Geofabrik hält Änderungen nur etwa drei Monate vor. War der Dienst länger aus, ist ein neuer Import nötig.
- Die Quelle bleibt mit `REPLICATION_SERVER` austauschbar.

## Verworfen
- **Laufend nachfragen:** fände auch späte Dateien am selben Tag, belastet den Server aber mit vielen Abfragen.
- **openstreetmap.fr:** aktueller, aber viele Abrufe auf einem ausgelasteten Server.
- **planet.openstreetmap.org:** nur weltweite Änderungen, der Bestand würde mit fremden Daten wachsen. Ein Filter
  müsste im Bestand nachsehen, denn geänderte Ways enthalten keine Koordinaten.
