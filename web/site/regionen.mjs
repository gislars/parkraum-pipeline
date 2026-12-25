import * as maplibregl from './maplibre/maplibre-gl.mjs'
import {
  $, GERMAN, attribution, background, base, boundsOf, coverage, element, fileLinks, loadRegions, number, regionPage, showTable,
} from './common.mjs'

const COLUMNS = [
  { key: 'label', title: 'Region' },
  { key: 'capacity', title: 'Stellplätze', numeric: true },
  { key: 'coverage_percent', title: 'erfasst', numeric: true },
  { key: 'density', title: 'je km²', numeric: true },
  { key: 'calculated_at', title: 'Berechnet am' },
  { title: 'Downloads' },
]

const link = ({ name }) => regionPage(name)

function row(region) {
  const known = region.calculated_at !== undefined
  const cell = (value) => element('td', { className: 'number', textContent: known ? value : '–' })
  const name = element('td', {}, element('a', { href: link(region), textContent: region.label }))
  if (!known) name.append(element('small', { textContent: 'noch keine Zahlen' }))
  if (region.open_cells) name.append(element('small', { textContent: 'wird noch berechnet, Zahlen vorläufig' }))
  return element(
    'tr',
    {},
    name,
    cell(number(region.capacity)),
    cell(coverage(region.coverage_percent)),
    cell(number(region.density)),
    element('td', { textContent: known ? new Date(region.calculated_at).toLocaleDateString('de-DE') : '–' }),
    element('td', {}, region.hasFiles ? fileLinks(region.name) : '–'),
  )
}

function showMap(regions) {
  const data = {
    type: 'FeatureCollection',
    features: regions.map(({ geometry }) => ({ type: 'Feature', properties: {}, geometry })),
  }
  const paint = { 'line-color': '#0b5cad', 'line-width': 2 }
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
  $('summary').textContent = regions.length
    ? `${number(regions.length)} ${regions.length === 1 ? 'Region ist' : 'Regionen sind'} importiert. Ein Klick auf Punkt oder Namen öffnet die Statistik mit Bezirken und Stadtteilen.`
    : 'Noch keine Region angelegt.'
  showTable($('head'), $('rows'), COLUMNS, regions, row)
  showMap(regions)
} catch (error) {
  console.error(error)
  $('summary').textContent = `Die API unter ${base}api/ antwortet gerade nicht.`
}
