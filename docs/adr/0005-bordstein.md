# 0005: Bordstein am Fahrbahnrand

Status: ersetzt durch [0008](0008-fahrgasse.md)

## Kontext
Die alte Pipeline verrechnete die Breite der Parkstreifen beider Seiten mit der Fahrbahn. Einseitiges
Parken verschob dadurch die Linien, was mehrere Korrekturen nach sich zog.

## Entscheidung
Der Bordstein liegt immer um die halbe Fahrbahnbreite neben der OSM-Linie, unabhängig vom Parken.

## Folgen
Eine einfache Regel ohne Sonderfälle. Liegt die OSM-Linie nicht in der Mitte der Fahrbahn, ist auch der
Bordstein verschoben. Die alte Sonderregel für einspurige Einbahnstraßen entfällt.
