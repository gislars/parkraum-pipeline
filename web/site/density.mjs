// Klassen der Ansicht „Stellplätze je Straße“ (`streets.mjs`), gleich in den QGIS-Stilen `street_section.qml` und
// `street_section_side.qml`. Nach `export default` darf deshalb nur gültiges JSON stehen.
//
// below: Stellplätze je 100 m Straße, die letzte Klasse ist nach oben offen. color: Stelle in `scale` aus `colors.mjs`.
// width: Linienbreite in Pixeln ab Zoom 16. Breite und Farbe wachsen zusammen, damit niemand auf die Farbe angewiesen
// ist. min_coverage: Anteil in Prozent, darunter gilt ein Abschnitt als nicht erfasst.
// zoom: Anteil dieser Breite je Zoomstufe, dazwischen gleichmäßig. two_lines: zusätzlicher Anteil für jede Linie
// einer Straße mit zwei Fahrbahnen, sonst wüchsen beide zu einem Balken zusammen, der wie eine höhere Klasse aussieht.
export default {
  "min_coverage": 50,
  "zoom": [
    { "level": 13, "width": 0.4, "two_lines": 0.6 },
    { "level": 14, "width": 0.55, "two_lines": 0.6 },
    { "level": 15, "width": 0.75, "two_lines": 0.6 },
    { "level": 16, "width": 1, "two_lines": 0.8 },
    { "level": 17, "width": 1, "two_lines": 1 }
  ],
  "classes": [
    { "below": 15, "color": 0, "width": 3 },
    { "below": 25, "color": 2, "width": 5 },
    { "below": 35, "color": 3, "width": 7.5 },
    { "below": null, "color": 4, "width": 10 }
  ]
}
