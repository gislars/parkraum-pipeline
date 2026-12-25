# 0010: Ein laufend aktualisierter Bestand, Regionen als Grenzen darin

Status: angenommen, Dezember 2026. Ersetzt [0003](0003-veroeffentlichen.md).

## Kontext
Die alte Pipeline führt die Extrakte aller Regionen zusammen, importiert sie neu und rechnet danach
alles. Mit jeder Region dauert das länger; stündlich oder minütlich ist das nicht möglich. Diffs allein
helfen bei neuen Regionen nicht, denn sie enthalten nur Änderungen und keinen Altbestand.

## Messung
Berlin (OSM-Stand August 2024, 83 MB) mit echten Änderungen der folgenden Tage, auf einem Rechner mit
20 Kernen und NVMe-Speicher:

| | Berlin | Deutschland, hochgerechnet (59-fache Dateigröße) |
|---|---|---|
| Import mit Aktualisierungsdaten | 40 s | rund 40 Minuten |
| OSM-Bestand | 1 GB | rund 60 GB, wächst mit den Diffs |
| Ergebnis | 0,5 GB | höchstens 30 GB, wenn überall gerechnet wird |
| alles berechnen, 6 Prozesse | 20 s, 1.554 Kacheln | rund 20 Minuten |
| ein Tag Änderungen einspielen und rechnen | 5 s + 13 s, 382 Kacheln | – |
| eine Stunde Änderungen rechnen | 1,1 s, 23 Kacheln | – |

Die Werte für Deutschland sind nicht gemessen. Nach drei Diffs stimmten alle 50.652 Segmente, 109.775
Bordsteine und 526.680 Stellplätze bis auf die letzte Stelle mit einer vollständigen Berechnung überein.

Gegen den echten Server getestet am 23. Dezember 2026 (Berlin mit 101 MB, 1.560 Kacheln, 147.693
Segmente): 3,5 Stunden Rückstand waren in 84 s aufgeholt und 122 Kacheln in 15 s berechnet, das Ergebnis
war danach gleich einer vollständigen Berechnung. Im Minutentakt dauerte ein Durchgang ohne Änderung in
Berlin 1 bis 4 s, der Bestand lag gut eine Minute hinter OSM.

## Entscheidung
- **Bestand:** Deutschland wird einmal importiert und mit Diffs fortgeschrieben. Alle Knoten bleiben
  erhalten, sonst fehlen neuen Ways die Koordinaten.
- **Quelle der Diffs** (ersetzt durch [0024](0024-taegliche-aenderungen.md)): Minuten-Diffs von openstreetmap.fr, die nur Deutschland enthalten (in einer Probe
  1,4 KB statt 73 KB weltweit). Weltweite Diffs würden den Bestand mit fremden Knoten füllen.
- **Region:** eine Zeile mit Name und Grenze. Eine neue Region stellt ihre Kacheln in die Warteschlange
  und braucht keinen Import.
- **Änderungen:** osm2pgsql meldet betroffene Kacheln (`define_expire_output`). Gerechnet werden nur
  Kacheln, die in einer Region liegen, mit Rand für Kreuzungen und angrenzende Ways.
- **Warteschlange:** eine Tabelle in PostgreSQL. Mehrere Prozesse können sie gleichzeitig abarbeiten.
- **Veröffentlichen:** je Stapel Kacheln in einer Transaktion. Scheitert er, wird er geteilt, bis nur die
  fehlerhafte Kachel übrig ist. Dort bleibt das alte Ergebnis stehen.
- **Kontrolle:** Schrittweise aktualisiert muss dasselbe ergeben wie vollständig berechnet.

## Folgen
- Leser sehen je Stapel immer einen vollständigen Stand, benachbarte Kacheln können aber kurz
  verschieden alt sein.
- Ändern sich die Ergebnistabellen selbst, wird das Ergebnis geleert und neu aufgebaut. Für Deutschland
  wäre ein Aufbau neben dem alten Ergebnis besser; das ist noch offen.
- Regionsgrenzen sind Kopien und folgen Änderungen in OSM nicht.
- Rohdaten liegen in EPSG:3857, denn osm2pgsql meldet Kacheln nur dafür.
- IDs sind stabil und ergeben sich aus OSM-ID, Seite und Abschnitt.
- Gerechnet wird in der UTM-Zone der Kachel statt überall in EPSG:25833, das im Westen Deutschlands
  Längen um etwa 0,5 % verfälscht.
- Regionen außerhalb Deutschlands, etwa Linköping, brauchen später einen eigenen Bestand mit demselben
  Code.

## Verworfen
- **Ein Bestand je Region:** Jede Region bräuchte eigene Diffs und einen eigenen Import.
- **Europa sofort:** ein Vielfaches an Speicher für bisher eine Region außerhalb Deutschlands.
