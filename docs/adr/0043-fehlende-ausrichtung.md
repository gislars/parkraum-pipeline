# 0043: Fehlende Ausrichtung von Parkflächen aus Way und Tiefe

Status: angenommen, Januar 2027. Ersetzt in [0040](0040-stellplaetze-der-parkflaechen.md) die Regel, dass Parkflächen ohne
`orientation` immer längs zählen.

## Kontext
Ohne `orientation` zählte jede eingezeichnete Fläche als Längsparken, auch wenn sie 5 m tief ist. In Berlin betrifft das 62
gezählte Flächen zwischen 3,5 und 8,8 m Tiefe ohne erfasste Anzahl. Nach Augenmaß am Luftbild 2026 wird auf 57 davon quer oder
schräg geparkt, auf einer längs, 4 sind nicht erkennbar. Von den Flächen dieser Tiefe mit erfasster Ausrichtung sind 0,8 %
als längs eingetragen.

Laut OSM-Wiki gelten die Parktags am Way auch dort weiter, wo nur einzelne Flächen eingezeichnet sind, und die Angaben der
Fläche gehen an ihrer Stelle vor. Was gilt, wenn der Fläche eine Angabe fehlt, regelt das Wiki nicht.

## Entscheidung
Fehlen einer Fläche `orientation` und `capacity`:

1. **Unter 3,5 m Tiefe** (`area_assumed_max_m`) zählt sie weiter längs.
2. **Sonst gilt die Angabe am Way** für diese Straßenseite. `parallel` zählt nur, wenn auch die Lage (`lane`,
   `street_side` …) übereinstimmt: Neben einer tiefen Parkbucht meint es meist die Reihe auf der Fahrbahn. Es zählt
   auch nicht, wenn am Way eine Anzahl steht: Dann ist nicht zu erkennen, ob es eingetragen oder nur angenommen ist.
3. **Ohne Angabe am Way** zählt sie als Querparken.

Ausgenommen sind Mittelstreifen, Flächen für bestimmte Fahrzeuge und solche ab 8,8 m Tiefe. Die Breite der Fahrbahn rechnet
ohne diese Annahme.

**Ein eingetragenes `orientation` gilt immer,** auch wenn es nicht zur Tiefe passt. Falsche Tags werden gemeldet, nicht
ausgeglichen.

**Hinweise:** `orientation_assumed` bleibt und nennt Annahme, Tiefe und die Angabe am Way. Er empfiehlt keinen Wert, denn
die Annahme kann falsch sein: Ob quer oder schräg geparkt wird, zeigt der Umriss nicht zuverlässig. `area_too_deep` gilt
ab der Länge, auf der quer zwei Autos Platz haben (4,9 m, bei Behindertenparkplätzen 7,2 m), vorher ab 6,5 m.

## Folgen
- Die betroffenen Flächen in Berlin haben zusammen gut doppelt so viele Stellplätze wie vorher.
- Wird schräg geparkt und steht das nicht am Way, zählt die Fläche als quer und bekommt etwa ein Viertel zu viele Plätze.
- `orientation` in `api` kann an diesen Flächen `perpendicular` oder `diagonal` sein, obwohl das Tag fehlt, in
  `api.parking_area` auch an privaten Flächen ohne Stellplätze.

## Verworfen
- **Ein falsches `parallel` überstimmen:** Auf 5 von 32 so erfassten tiefen Flächen wird wirklich längs geparkt (ADR 0040),
  und der Fehler in OSM bliebe verborgen.
- **Nachbarflächen auswerten:** In der Max-Herrmann-Straße sind sie alle gleich falsch erfasst.
- **Schräg am Umriss erkennen:** Von den schräg erfassten Flächen haben nur 60 % einen schrägen Umriss, von den quer
  erfassten 7 %.
