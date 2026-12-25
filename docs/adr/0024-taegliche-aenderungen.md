# 0024: Tägliche OSM-Änderungen von Geofabrik

Status: angenommen, Dezember 2026. Ersetzt die Quelle der Diffs aus [0010](0010-regionen.md).

## Kontext
`make follow` holte bisher Minuten-Diffs von openstreetmap.fr. Parkdaten ändern sich langsam, und für Statistik und
Downloads genügt ein Takt von Stunden. Trotzdem fielen rund 1.440 Dateien am Tag an, denn ein längerer Takt
bündelt nur die Abrufe. Nutzungsbedingungen haben wir für den Server nicht gefunden, bei Überlast sperren die
Betreiber IP-Adressen ([Forum, Oktober 2026](https://community.openstreetmap.org/t/replication-via-openstreetmap-fr-returns-http-403/149272)).

## Entscheidung
- **Quelle:** Geofabrik, eine Datei am Tag, auf Deutschland zugeschnitten. Geofabrik
  [empfiehlt](https://blog.geofabrik.de/index.php/2025/09/10/download-responsibly/), große Gebiete täglich über
  Änderungen aktuell zu halten.
- **Takt:** `make follow` fragt alle 6 Stunden nach und erneuert im selben Lauf Statistik und Downloads. Gibt es
  nichts Neues, wird nur eine kleine Statusdatei geladen.

## Folgen
- Eine Änderung in OSM erscheint erst nach ein bis zwei Tagen.
- Geofabrik hält Änderungen nur etwa drei Monate vor. War der Dienst länger aus, ist ein neuer Import nötig.
- Die Quelle bleibt mit `REPLICATION_SERVER` austauschbar.

## Verworfen
- **openstreetmap.fr:** aktueller, aber viele Abrufe auf einem ausgelasteten Server.
- **planet.openstreetmap.org:** nur weltweite Änderungen, der Bestand würde mit fremden Daten wachsen. Ein Filter
  müsste im Bestand nachsehen, denn geänderte Ways enthalten keine Koordinaten.
