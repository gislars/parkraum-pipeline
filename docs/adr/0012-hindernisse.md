# 0012: Hindernisse auf den Parkstreifen versetzen

Status: angenommen, Dezember 2026

## Kontext
Bäume, Poller, Fahrradständer und Sperrflächen verkleinern Parkstreifen. Kartiert sind sie dort, wo sie
stehen, oft ein bis zwei Meter neben der berechneten Bordsteinlinie. Mit festen Puffern um den Kartenpunkt
blieben rund 40 % der markierten Bäume in Berlin ohne Wirkung. Gleich erfasste Bäume zählten so mal und
mal nicht, wie in [#106](https://github.com/osmberlin/osm-parking-processing/issues/106) beschrieben.

## Entscheidung
- **Es zählen:** alles mit `obstacle:parking=yes` als Punkt, Linie oder Fläche (#89). Ohne dieses Tag nur
  Laderampen, Parklets, `area:highway=prohibited` sowie Mobilitätsstationen (`amenity=mobility_hub`) und
  Abstellanlagen für Zweiräder und E-Scooter mit der Position `lane`, `street_side`, `shoulder` oder
  `kerb_extension`.
- **Lage:** Das Hindernis gilt für den nächsten Parkstreifen, höchstens 5 m entfernt, ohne
  `obstacle:parking` und bei anderen Objekten als Laderampen höchstens 3 m. Es wirkt nie über die Straße
  hinweg und reicht bei Bedarf in den anschließenden Way.
- **Größe:** Punkte haben einen Radius je Art, Linien und Flächen ihre eigene Länge entlang des
  Bordsteins und 0,3 m Rand.
- **Fahrradständer als Punkt** brauchen 1,6 m je Bügel, höchstens fünf Bügel. Bisher war die Lücke 2 m
  breit, unabhängig von der Kapazität; mit `obstacle:parking` waren 1,6 m je Bügel der Radius.
- **Parkflächen** werden nur von Hindernissen geteilt, die in ihnen liegen. Eine erfasste Kapazität
  bleibt gleich. Das ergänzt [ADR 0009](0009-parkflaechen.md).
- **Bäume und Poller ohne Tag zählen nicht.** Die Bäume bis 1 m neben einem Streifen würden etwa 39.000
  Stellplätze kosten, obwohl niemand sie als Hindernis erfasst hat.
- **Poller sperren oft eine ganze Abstellfläche ab,** etwa eine Mobilitätsstation. Dann zählt diese Fläche.
  Auch Gruppen von Pollern zählen nicht für sich: Ohne erfasste Fläche ist oft unklar, ob sie auf der Fahrbahn
  oder auf dem Gehweg stehen. In Berlin geht es dabei um rund 100 Stellplätze. Nachtragen lässt sich das in OSM,
  als Fläche oder mit `obstacle:parking=yes`.

## Folgen
In Berlin (Dezember 2026) entfallen 14.308 von 1.190.515 Stellplätzen (1,2 %). Mobilitätsstationen, später
ergänzt, kosten weitere 282. Hindernisse an einem Abschnitt mit Parkverbot wirken nicht auf den Parkstreifen
daneben. Sperrflächen, die nur als Eigenschaft einer Radspur oder Straße erfasst sind, bleiben
unberücksichtigt (#40).
