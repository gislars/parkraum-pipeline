# 0001: Neu beginnen und schrittweise übernehmen

Status: angenommen, Dezember 2026

## Kontext
Die bisherige Pipeline ist gewachsen: rund 3.100 Zeilen in einer SQL-Datei, mehrfach vorhandene
Skripte, widersprüchliche Konstanten, keine automatisierten Tests. Sie enthält aber viel Wissen über
Sonderfälle.

## Entscheidung
Neues Repository ohne alte Historie. Jede fachliche Regel wird einzeln übernommen, mit eigenem Test
und Eintrag in der Migrationsliste. Views mit alten Namen erleichtern Nutzern den Wechsel.

## Folgen
Beide Pipelines bestehen eine Zeit lang nebeneinander. Abweichungen sind dokumentiert statt zufällig.
