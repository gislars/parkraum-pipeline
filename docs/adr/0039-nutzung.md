# 0039: Nutzung der Website zählen, ohne Besucher zu verfolgen

Status: angenommen, Dezember 2026. Ergänzt [0029](0029-diagramme.md) und [0030](0030-missbrauch.md).

## Kontext
Welche Seiten, Regionen und Downloads gefragt sind, war nicht zu sehen, ebenso wenig die Last durch Bots.

## Entscheidung
- **Zählen im Webserver:** `web/metrics.js` erhöht je Anfrage Zähler für Seite, Region, Datei und verweisende Domain.
  Es gibt kein Skript im Browser, keine Cookies und keine Kennung für Besucher.
- **Nur Seiten, die ein Browser öffnet:** Er schickt dabei `Sec-Fetch-Mode: navigate` mit. Bots, die sich zu erkennen
  geben, zählen getrennt.
- **Karte je Region:** Die Adresse der Karte nennt die Region meist nicht. Gezählt werden deshalb die Kacheln, die unsere
  eigene Karte lädt, und nach dem Rechteck um jede Region zugeordnet. Es gilt das kleinste, das passt.
- **Downloads:** Ein Abruf zählt, wenn er die ganze Datei verlangt, getrennt nach vollständig und abgebrochen.
- **Vier Arten von Zugriffen** für die Last: Browser auf unseren Seiten, andere Websites mit eingebundenen Kacheln, Bots
  und Programme. Programme sind alles ohne die Merkmale eines Browsers, also QGIS und Skripte, aber auch getarnte Bots,
  denen diese Merkmale fehlen.
- **Verteilte Bots** mit tausenden Adressen fallen an der Anzahl gerade aktiver Adressen auf und daran, wie oft die
  Obergrenze für alle greift. Eigene Alarme gibt es dafür vorerst nicht, beides steht im Dashboard.
  Die Adressen liegen dafür bis 5 Minuten nach der letzten Anfrage im Arbeitsspeicher, bei wenig Betrieb auch etwas
  länger. Ausgegeben wird nur ihre Anzahl.
- **Feste Werte statt freier Eingaben:** Regionen müssen vorhanden sein, Bots in einer Liste stehen, und die Anzahl der
  Domains ist begrenzt. Sonst könnte jeder den Speicher mit erfundenen Namen füllen. Ist die Liste der Domains voll,
  zählen neue als „andere“, bis alte nach einem Tag ohne Aufruf verfallen.
- **Eigenes Dashboard „Nutzung“:** Die geprüften fertigen Dashboards für Besuche brauchen Loki und damit alle
  Zugriffsprotokolle samt IP-Adressen, die für Prometheus zeigen nur die Last.

### Recht
- § 25 TDDDG verlangt eine Einwilligung für das Speichern oder Auslesen auf dem Gerät, mit Ausnahmen in Absatz 2.
- Die Zählung speichert nichts auf dem Gerät und führt dort kein Skript aus. Sie wertet nur die Anfrage selbst aus.
- Für die reine Zahl der Seitenaufrufe reicht es laut
  [DSK](https://datenschutzkonferenz-online.de/media/oh/OH_Digitale_Dienste.pdf) (Rn. 88), je Abruf einen Zähler zu erhöhen.
- Der [EDSA](https://www.edpb.europa.eu/system/files/2024-10/edpb_guidelines_202302_technical_scope_art_53_eprivacydirective_v2_en_0.pdf)
  nennt Skripte, die Angaben vom Gerät senden, einen Zugriff (Rn. 33). Auch das Sammeln über HTTP-Header kann darunter
  fallen, als Beispiel nennt er Fingerprinting (Rn. 43). Einen Fingerprint bildet die Zählung nicht.
- IP-Adressen behandelt das Projekt als personenbezogen, auch im Arbeitsspeicher.
- Jede Erweiterung der Zählung neu prüfen.

## Folgen
- Gezählt werden Aufrufe, keine Besucher. Verweildauer und Wege durch die Website bleiben unbekannt.
- Kacheln sind keine Aufrufe: Wer viel verschiebt, zählt mehr. Sie taugen für Reihenfolge und Verlauf. Nahe der Grenze
  zählen auch Kacheln der Nachbarn.
- Kleine Zahlen schwanken stark: Bei 30 unabhängigen Aufrufen sind es rund ± 11 allein durch Zufall (95 %).
- Getarnte Bots mit echtem Browser zählen als Besuche. User-Agent und Verweis lassen sich fälschen.
- Bei sehr wenig Betrieb ließe sich ein Zählerschritt über die Uhrzeit mit dem Protokoll des Reverse Proxy verbinden,
  solange dieses besteht.
- Der Verlauf reicht so weit zurück wie Prometheus speichert, 90 Tage.
- Ein Neustart des Webservers verliert höchstens, was seit der letzten Abfrage vor 30 Sekunden dazukam.

## Verworfen
- **Matomo:** bräuchte zusätzlich PHP und eine zweite Datenbank. Üblich ist ein Skript im Browser, das Angaben vom Gerät
  sendet (siehe „Recht“). Die Auswertung von Zugriffsprotokollen bräuchte die Protokolle samt IP-Adressen.
