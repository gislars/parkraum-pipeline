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
3. **Aufstellung** immer wie in `orientation`, ohne Angabe längs. Falsche Tags werden nicht ausgeglichen.
4. **Platz je Auto** entlang der Straße: längs 5,6 m, quer 2,45 m, schräg 2,45 m ÷ sin(Winkel). Behindertenparkplätze, die
   nicht längs liegen: 3,6 m.
5. **Unterbrechungen:** Teilen Bäume, Zufahrten oder Einschnitte die Fläche, zählen nur die freien Stücke, zusammen
   höchstens so lang wie die Fläche.
6. **Anzahl** = Länge ÷ Platz je Auto, gerundet, je Stück einzeln, zusammen mindestens 1.

**Winkel:** Er folgt dem Ende der Fläche, an dem man zuerst vorbeifährt, sonst dem anderen. Brauchbar ist eine gerade
Kante mit 40 bis 70° über mindestens 60 % der Tiefe. Zeigt der Umriss keinen Winkel, gelten 52°, also 3,11 m je Auto.

**Unverändert:** `capacity` hat Vorrang. Unter 1,4 m Tiefe gibt es keinen Platz ([0038](0038-form-der-parkflaechen.md)).
Flächen ab 8,8 m Tiefe haben mehrere Reihen und wurden nicht untersucht. Auch Parkstreifen an Straßenlinien und einzeln
als Punkt erfasste Plätze rechnen wie bisher.

**Hinweis `capacity_differs`:** Zwei Plätze Unterschied genügen nicht mehr. Die Länge je erfasstem Platz muss auch
außerhalb dessen liegen, was beim Parken vorkommt:

| Aufstellung | zu eng unter | zu weit über |
|---|---|---|
| längs | 4,6 m | 9,0 m |
| quer | 2,0 m | 3,9 m |
| schräg | 2,1 m | 1,6-facher Platz je Auto, bei 52° 5,0 m |

Nicht gemeldet werden quer oder schräg erfasste Flächen unter 3,5 m Tiefe, dafür gibt es `area_too_shallow`, und solche mit
nur einem erfassten Platz.

## Vergleich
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

Die Pipeline meldet 23 der 24 Flächen: Way 1432294636, für die Prüfer unklar, erscheint nicht.

Von den 48 Fehlern meldet `area_too_shallow` 12 weitere, 20 bleiben ohne Hinweis. Die Grenzen wurden an denselben 122
Flächen gewählt.

## Verworfen
- **Aufstellung aus der Tiefe ableiten,** wenn `orientation` nicht passt: Das träfe etwas öfter, würde Fehler in OSM aber
  verdecken.
- **Winkel nach der Tiefe begrenzen:** kein Gewinn.
- **Gekürzte Länge auch ohne Teilung:** Endet eine Fläche an einer Kreuzung oder Querung, stimmt die ganze Länge öfter
  (87,7 statt 86,6 % von 1.357 Flächen). Der Umriss spart die Stelle meist schon aus.

## Folgen
- In Berlin sind es auf 28.670 Flächen ohne erfasste Anzahl rund 1,9 % mehr Stellplätze: 4.673 Flächen bekommen mehr,
  1.623 weniger.
- Bei geteilten Flächen sinkt der Fehler von 1,80 auf 1,36 Plätze (133 Flächen mit bekannter Anzahl).
- Ragt eine Fläche über das Ende der Straße hinaus, zählt sie ganz, auch wenn ihr Streifen kürzer ist.
- Als längs erfasste Flächen, auf denen quer geparkt wird, bekommen weiter zu wenige Plätze, bis das Tag berichtigt ist.
