import * as maplibregl from './maplibre/maplibre-gl.mjs'
import COLORS from './colors.mjs'
import {
  $, GERMAN, attribution, background, boundsOf, coverageCell, element, loadRegions, number, regionPage, showTable,
} from './common.mjs'

const COLUMNS = [
  { key: 'label', title: 'Region' },
  { key: 'coverage_percent', title: 'erfasst', numeric: true },
  { key: 'capacity', title: 'Stellplätze am Straßenrand', numeric: true },
]

const link = ({ name }) => regionPage(name)

function row(region) {
  const known = region.calculated_at !== undefined
  const name = element('td', {}, element('a', { href: link(region), textContent: region.label }))
  if (!known) name.append(element('small', { textContent: 'noch keine Zahlen' }))
  if (region.open_cells) name.append(element('small', { textContent: 'wird noch berechnet, Zahlen vorläufig' }))
  const capacity = element('td', { className: 'number', textContent: known ? number(region.capacity) : '–' })
  if (region.is_comparable === false) capacity.append(element('small', { textContent: 'bisher erfasst' }))
  return element('tr', {}, name, coverageCell(region.coverage_percent), capacity)
}

function showMap(regions) {
  const data = {
    type: 'FeatureCollection',
    features: regions.map(({ geometry }) => ({ type: 'Feature', properties: {}, geometry })),
  }
  const paint = { 'line-color': COLORS.accent, 'line-width': 2 }
  const map = new maplibregl.Map({
    container: 'map',
    bounds: [5.8, 47.2, 15.1, 55.1],
    fitBoundsOptions: { padding: 10 },
    // Auf dem Handy soll sich die Seite weiter scrollen lassen.
    cooperativeGestures: true,
    locale: GERMAN,
    style: {
      version: 8,
      sources: { background, region: { type: 'geojson', data, attribution } },
      layers: [
        { id: 'background', type: 'raster', source: 'background' },
        { id: 'region', type: 'line', source: 'region', paint },
      ],
    },
  })
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }))
  for (const region of regions) {
    // In der Deutschlandkarte sind die Flächen zu klein, deshalb zusätzlich ein Punkt.
    const pin = element('a', { className: 'pin', href: link(region), title: region.label })
    pin.setAttribute('aria-label', region.label)
    new maplibregl.Marker({ element: pin }).setLngLat(boundsOf(region.geometry).getCenter()).addTo(map)
  }
}

try {
  const { regions } = await loadRegions()
  const osm = regions.find((region) => region.osm_timestamp)?.osm_timestamp
  $('summary').textContent = regions.length
    ? `Ein Klick auf eine Region öffnet ihre Statistik.${osm ? ` Stand: ${new Date(osm).toLocaleDateString('de-DE')}.` : ''}`
    : 'Noch keine Region angelegt.'
  showTable($('head'), $('rows'), COLUMNS, regions, row)
  // Ohne Karte bleibt die Tabelle.
  try {
    showMap(regions)
  } catch (error) {
    console.error(error)
    $('map').hidden = true
  }
} catch (error) {
  console.error(error)
  $('summary').textContent = 'Die Zahlen lassen sich gerade nicht laden. Bitte später noch einmal versuchen.'
}
