# 0018: Fußgängerzonen ohne Parktags sind keine Datenlücke

Status: angenommen, Dezember 2026

## Kontext
Straßenseiten ohne Parktags galten überall als `unknown`, auch in Fußgängerzonen (`highway=pedestrian`). Dort
erwartet aber niemand Angaben zum Parken (Issue
[#101](https://github.com/osmberlin/osm-parking-processing/issues/101)). Ausschließen lassen sie sich nicht,
denn an einigen ist Parken erfasst. Außerdem rechneten wir sie ohne Breitenangabe mit 11 m wie Wohnstraßen.

## Entscheidung
- **Neuer Status `not_expected`** für Seiten von Fußgängerzonen ohne Parktags. Die Erfassungsquote in
  `parkraum status` lässt sie aus.
- **Erfasstes Parken** zählt dort wie an jeder anderen Straße.
- **Breite** ohne Angabe 5 m. Die 106 Berliner Fußgängerzonen mit Breitenangabe sind im Median 5,1 m breit.
- **Einmündungen** halten wie an anderen Straßen 5 m Abstand (§ 12 Abs. 3 Nr. 1 StVO).

Verworfen: Einmündungen wie Grundstücksausfahrten zu behandeln, weil § 10 StVO beide zusammen nennt. Eine
Quelle, die den Fall ausdrücklich regelt, haben wir nicht gefunden. Der
[Bundesgerichtshof](https://lexetius.com/2007,3886) nennt aber auch die Ausfahrt aus einem
verkehrsberuhigten Bereich, für die § 10 genauso gilt, eine Einmündung. In Berlin geht es um etwa 48
Stellplätze.

## Folgen
In Berlin (Dezember 2026) wechseln 836 Straßenseiten mit 64 km zu `not_expected`, die Erfassungsquote steigt
von 94,5 auf 95,0 %. Durch die schmaleren Fußgängerzonen kommen 16 Stellplätze hinzu.

Verkehrsberuhigte Bereiche (`living_street`) ohne Parktags bleiben `unknown`: Parken ist dort nur auf
gekennzeichneten Flächen erlaubt, und ob es welche gibt, sagt nur ein Tag.
