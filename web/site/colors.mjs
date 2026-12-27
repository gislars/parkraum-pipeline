// Alle Farben der Karte und Diagramme. Der Export liest sie auch für die QGIS-Stile (`src/parkraum/qgis/`):
// Nach `export default` darf deshalb nur gültiges JSON stehen. Farben der Seite selbst stehen in `style.css`.
//
// blue bis dark sind bei Farbfehlsichtigkeit unterscheidbar: Der kleinste Abstand zweier Farben beträgt 12,8
// (CIEDE2000), nachgerechnet für Rot-, Grün- und Blauschwäche. Neue Farben ebenso prüfen, und nie zwei sehr dunkle
// zusammen: Die sind trotz großem Abstand kaum zu unterscheiden.
export default {
  "blue": "#0462d3",
  "green": "#51b39a",
  "yellow": "#eaa000",
  "red": "#bc4e00",
  "purple": "#ad7ce8",
  "pale": "#d8f3ff",
  "dark": "#4a5058",

  "accent": "#0b5cad",
  "text": "#1c2530",
  "none": "#9aa3ad",
  "white": "#ffffff",

  "space": "#a080a0",
  "parking_area": "#8fb8e0",
  "parking_area_border": "#2f6496",
  "parking_lot": "#ffe080",
  "parking_lot_border": "#8a6a00",
  "parking_entrance": "#7a3ff2",
  "no_parking": "#000000",
  "not_recorded": "#e0409a",
  "street": "#7fe3f0",

  "track": "#eef1f4",
  "axis": "#8a95a3",
  "old_tags": "#b07c00",
  "scale": ["#cfe1f5", "#9cc3ea", "#5f9bd6", "#2a69ad", "#0c3a70"]
}
