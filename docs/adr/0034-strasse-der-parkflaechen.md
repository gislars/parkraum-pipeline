# 0034: Straßenname und Parktags bestimmen die Straße mit

Status: angenommen, Dezember 2026. Ergänzt [0009](0009-parkflaechen.md).

## Kontext
Eine Parkfläche gehörte bisher immer zur Straße mit dem nächsten Bordstein. An Ecken, Wendeplätzen und weiten Kreuzungen
ist das oft Zufall: Mehrere Straßen sind fast gleich nah, oder ihre Linie beginnt erst ein Stück hinter der Fläche.

## Entscheidung
Drei Merkmale sprechen für eine andere Straße als die am nächsten Bordstein:

- **Name:** `street:name` der Fläche nennt sie.
- **Parktags:** Nur sie hat auf dieser Seite `parking=separate`, die nächste nicht.
- **Abstand:** Ihr Bordstein ist höchstens um `area_tie_m` weiter von der Mitte der Fläche entfernt.

Treffen zwei davon zu, gehört die Fläche zu ihr, höchstens `area_name_reach_m` weit. Eines allein reicht nicht, denn jedes
kann falsch sein. Trägt die nächste Straße schon den Namen aus `street:name`, bleibt es bei ihr.

- **Nur die Straße wechselt:** Der Streifen bleibt am nächsten Bordstein. An der anderen Straße gibt es neben der Fläche oft
  keinen, ihre Stellplätze gingen sonst verloren.
- **Weiter als `area_reach_m`:** Liegt gar kein Bordstein so nah, zählt der nächste mit `parking=separate` bis
  `area_name_reach_m`. Kein anderer Weg darf näher sein, sonst bekämen Flächen an Zufahrten eine Straße, an der sie
  nicht liegen. In Berlin wären das über 50, richtig sind 4.
- **Name passt nicht:** Nennt `street:name` am Ende eine andere Straße als die zugeordnete, meldet das
  `street_name_mismatch` mit beiden Namen. Berichtigt wird das in OSM, nicht bei uns.
- **Straße ohne Namen:** kein Hinweis. An einer Zufahrt nennt `street:name` oft die Adresse der Häuser.

Verworfen: der Name geht immer vor. Er ist zu oft verwechselt, veraltet oder falsch geschrieben.

## Folgen
Die Zahl der Stellplätze ändert sich kaum, nur die wenigen weiter entfernten Flächen kommen hinzu. `street:name` steht
an Parkflächen bisher fast nur in Berlin, dort bei rund 19.450. Anderswo entscheiden Parktags und Abstand.

## Ergänzung: Straße quer zur Fläche
Führt die nächste Straße quer an der Fläche vorbei oder durch sie hindurch, liegt der Streifen falsch. Bei Way 35269674 in
Berlin, einer 96 m langen Insel mit einem Querweg in der Mitte, waren es zwei kurze Stücke mit zusammen 10 Stellplätzen.
Hat eine Straße an der langen Seite `parking=separate`, die nächste aber nicht, wechselt hier auch der Streifen zu ihr. Dafür
muss sie höchstens `area_reach_m` entfernt sein, neben der Mitte der Fläche verlaufen und ihr diese Seite zuwenden. Kleine
Flächen bleiben, wo sie sind: Ihre lange Seite ist womöglich nur die Tiefe eines Stellplatzes.

In Berlin ändert sich die Anzahl von allen Parkflächen nur auf dieser Insel, auf 72 in zwei vollen Reihen. Bäume zählen
erst, wenn sie in OSM mit `obstacle:parking=yes` eingetragen sind.
