# 0040: Stellplätze eingezeichneter Parkflächen aus Fläche und Tiefe

Status: angenommen, Dezember 2026. Ersetzt für Parkflächen bis 8,8 m Tiefe die Formel aus [0006](0006-kapazitaet.md) und
den Überstand aus [0035](0035-schraege-parkflaechen.md). Verlauf und Länge der Streifen bleiben unverändert.

## Kontext
Zwei gleich markierte Schrägparkflächen in der Wiener Straße in Berlin haben laut Luftbild je 40 Plätze, berechnet
waren 35. Fest angenommen waren 54° und 3,1 m je Auto, vor Ort sind es rund 60° und 2,7 m. Solche Fehler wachsen mit der
Länge. Außerdem hing die Anzahl davon ab, wie der Umriss auf den Bordstein übertragen wurde.

## Entscheidung
Für eingezeichnete Flächen ohne erfasste Anzahl:

1. **Tiefe** ist der Durchmesser des größten Kreises, der in die Fläche passt. **Länge** = Fläche ÷ Tiefe.
2. **Einzelplatz:** Quer- und Schrägflächen unter 3,8 m Tiefe und 6,5 m Länge haben einen Platz.
3. **Aufstellung** immer wie in `orientation`. Falsche Tags werden nicht ausgeglichen. Fehlt die Angabe, gilt
   [0043](0043-fehlende-ausrichtung.md).
4. **Platz je Auto** entlang der Straße: längs 5,6 m, quer 2,45 m, schräg 2,45 m ÷ sin(Winkel). Behindertenparkplätze, die
   nicht längs liegen: 3,6 m.
5. **Unterbrechungen:** Teilen Bäume, Zufahrten oder Einschnitte die Fläche, zählen nur die freien Stücke, zusammen
   höchstens so lang wie die Fläche.
6. **Anzahl** = Länge ÷ Platz je Auto, gerundet, je Stück einzeln, zusammen mindestens 1.

**Winkel:** Er folgt dem Ende der Fläche, an dem man zuerst vorbeifährt, sonst dem anderen. Brauchbar ist eine gerade
Kante mit 40 bis 70° über mindestens 60 % der Tiefe. Zeigt der Umriss keinen Winkel, gelten 52°, also 3,11 m je Auto.

**Unverändert:** `capacity` hat Vorrang. Unter 1,4 m Tiefe gibt es keinen Platz ([0038](0038-form-der-parkflaechen.md)).
Flächen ab 8,8 m Tiefe rechnen weiter mit dem Streifen am Bordstein. Auch Parkstreifen an Straßenlinien und einzeln
als Punkt erfasste Plätze rechnen wie bisher.

**Schätzung aus OSM:** Fehlt `capacity`, gilt bei Parkflächen an der Straße `est_capacity`, die Schätzung eines Mappers.
Das Tag haben in Berlin 52 Flächen: 33 weichen höchstens um 1 von der Berechnung ab, 8 um mindestens 5. Bei 7 dieser 8
liegt die Schätzung nach Augenmaß näher am Luftbild 2024, bei der achten verdecken Bäume die Sicht. Vor allem
Mittelinseln mit mehreren Reihen treffen wir sonst nicht. `capacity_source` ist dann `tag_estimated`, in den Tabellen der
alten Schnittstelle wie bei `capacity` `tag` oder `OSM`. Hinweise gibt es dazu nicht: Eine grobe Schätzung ist kein Fehler.

**Mehrere Reihen** lassen sich aus der Tiefe nicht ablesen. In Berlin gibt es 26 schräge Flächen mit 6,9 bis 8,8 m Tiefe
ohne `capacity`, für die eine Reihe gerechnet wird. Am Luftbild von 2024 stehen auf 8 davon zwei versetzte Reihen
(6,9 bis 8,1 m tief), auf 11 eine (7,0 bis 8,0 m), 7 sind unklar. Hier hilft nur
`capacity` in OSM.

**Hinweis `capacity_differs`:** Zwei Plätze Unterschied genügen nicht mehr. Die Länge je erfasstem Platz muss auch
außerhalb dessen liegen, was beim Parken vorkommt:

| Aufstellung | zu eng unter | zu weit über |
|---|---|---|
| längs | 4,6 m | 9,0 m |
| quer | 2,0 m | 3,9 m, ab 6 Plätzen 3,2 m |
| schräg | 2,1 m | 1,6-facher Platz je Auto, bei 52° 5,0 m |

Nicht gemeldet werden quer oder schräg erfasste Flächen unter 3,5 m Tiefe, dafür gibt es `area_too_shallow`, und solche mit
nur einem erfassten Platz.

Zu tief für die Ausrichtung ist eine längs erfasste Fläche ohne Anzahl ab 4 m (`area_too_deep`). Von den 49 solchen
Flächen in Berlin ab 3,5 m Tiefe und 6,5 m Länge (ohne Mittelstreifen, nach dem Luftbild 2026) liegen 16 unter 4 m: Auf
10 wird längs geparkt, auf 2 quer, 4 sind nicht erkennbar. Von den 32 darüber, die nicht nur für bestimmte Fahrzeuge
gelten, wird auf 25 quer geparkt, auf 5 längs, 2 sind nicht erkennbar. Ab welcher Länge das gilt, steht in
[0043](0043-fehlende-ausrichtung.md).

## Folgen
- In Berlin sind es auf 28.670 Flächen ohne erfasste Anzahl rund 1,9 % mehr Stellplätze: 4.673 Flächen bekommen mehr,
  1.623 weniger.
- Bei geteilten Flächen sinkt der Fehler von 1,80 auf 1,36 Plätze (133 Flächen mit bekannter Anzahl).
- Ragt eine Fläche über das Ende der Straße hinaus, zählt sie ganz, auch wenn ihr Streifen kürzer ist.
- Als längs erfasste Flächen, auf denen quer geparkt wird, bekommen weiter zu wenige Plätze, bis das Tag berichtigt ist.

### Vergleich mit erfassten Flächen
Gemessen an 3.048 Berliner Flächen mit erfasster Anzahl, an denen die Maße nicht eingestellt wurden:

| | mittlerer Fehler bisher | jetzt | genau bisher | jetzt |
|---|---|---|---|---|
| längs (1.706) | 0,10 | 0,07 | 92 % | 95 % |
| quer (1.061) | 0,42 | 0,28 | 70 % | 82 % |
| schräg (278) | 1,14 | 0,68 | 46 % | 65 % |
| alle, dazu 3 ohne Angabe | 0,31 | 0,20 | 80 % | 88 % |

Zum Hinweis haben zwei Prüfer (KI-Agenten) unabhängig voneinander 122 Flächen, die nach der neuen Berechnung um
mindestens 2 abweichen, am Luftbild 2024 gezählt, ohne die erfasste und die berechnete Anzahl zu kennen:

| | Hinweise | Fehler in OSM | OSM richtig | strittig oder unklar |
|---|---|---|---|---|
| ab 2 Plätzen Unterschied | 122 | 48 | 50 | 24 |
| mit den neuen Grenzen | 24 | 16 | 2 | 6 |
| dazu quer ab 6 Plätzen | 35 | 25 | 4 | 6 |

Eine der 35 Flächen meldet die Pipeline nicht, sie war für die Prüfer unklar.

Die engere Grenze ab 6 Plätzen findet vor allem Flächen, die quer erfasst sind, auf denen aber schräg geparkt wird: So
viele Querplätze sind selten alle über 3,2 m breit. Von den 11 neuen Hinweisen bestätigte das Luftbild 2024 neun, das von
2026 auch die beiden anderen. Ein Hinweis heißt trotzdem nur, dass die Angabe zu prüfen ist: Markierungen ändern sich, und
manche Plätze sind wirklich breiter.

Von den 48 Fehlern meldet `area_too_shallow` 12 weitere, 11 bleiben ohne Hinweis: Ihre Plätze sind genauso eng oder weit
wie auf vielen richtig erfassten Flächen. Die Grenzen wurden an denselben 122 Flächen
gewählt.

## Verworfen
- **Aufstellung aus der Tiefe ableiten,** wenn `orientation` nicht passt: Das träfe etwas öfter, würde Fehler in OSM aber
  verdecken.
- **Winkel nach der Tiefe begrenzen:** kein Gewinn.
- **Zwei Reihen ohne `location=median`,** auf jeder tiefen Fläche zwischen zwei Fahrbahnen: Das beträfe in Berlin drei
  Flächen, und wegen nicht erfasster Grünflächen kämen etwa 30, 38 und 44 statt rund 19, 24 und 18 Plätze heraus.
- **Gekürzte Länge auch ohne Teilung:** Endet eine Fläche an einer Kreuzung oder Querung, stimmt die ganze Länge öfter
  (87,7 statt 86,6 % von 1.357 Flächen). Der Umriss spart die Stelle meist schon aus.
