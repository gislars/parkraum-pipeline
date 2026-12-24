import * as maplibregl from './maplibre/maplibre-gl.mjs'
import {
  $, GERMAN, MANAGEMENT, NONE, attribution, background, base, boundsOf, details, element, fileLinks, getJson, items, loadRegions, number,
  showTable,
} from './common.mjs'

// Übliche Bedeutung von admin_level in Deutschland
const LEVELS = {
  4: 'Bundesländer',
  6: 'Kreise und kreisfreie Städte',
  7: 'Gemeindeverbände',
  8: 'Gemeinden',
  9: 'Bezirke',
  10: 'Stadtteile',
  11: 'Viertel',
}
const BLUES = ['#cfe1f5', '#9cc3ea', '#5f9bd6', '#2a69ad', '#0c3a70']
const METRICS = {
  coverage_percent: { label: 'Anteil erfasst', unit: ' %', steps: [25, 50, 75, 90] },
  density: { label: 'Stellplätze je km²', unit: '', steps: [500, 1000, 2000, 3000] },
  free_percent: { label: 'Anteil kostenlos, soweit bekannt', unit: ' %', steps: [25, 50, 75, 90] },
  unknown_percent: { label: 'Anteil ohne Angabe zur Gebühr', unit: ' %', steps: [5, 10, 20, 40] },
  on_kerb_percent: { label: 'Anteil auf dem Gehweg', unit: ' %', steps: [5, 10, 20, 40] },
}
const COLUMNS = [
  { key: 'label', title: 'Gebiet' },
  { key: 'coverage_percent', title: 'erfasst', numeric: true },
  { key: 'capacity', title: 'Stellplätze', numeric: true },
  { key: 'density', title: 'je km²', numeric: true },
  { key: 'free_percent', title: 'kostenlos*', numeric: true },
  { key: 'unknown_percent', title: 'Gebühr unbekannt', numeric: true },
  { key: 'on_kerb_percent', title: 'auf dem Gehweg', numeric: true },
  { key: 'lot_capacity', title: 'abseits der Straße', numeric: true },
]
const mapLink = (id) => `./?gebiet=${encodeURIComponent(id)}`
const missing = (value) => value === undefined || Number.isNaN(value)
const show = (value, unit = '', digits = 0) => (missing(value) ? '–' : `${number(value, digits)}${unit}`)

const withShares = (row) => ({
  ...row,
  label: row.label ?? row.name,
  coverage_percent: row.coverage_percent ?? undefined,
  density: row.capacity / row.area_km2,
  // Plätze ohne Angabe zur Gebühr würden den Anteil verfälschen.
  free_percent: (100 * row.capacity_free) / (row.capacity - row.capacity_management_unknown),
  unknown_percent: (100 * row.capacity_management_unknown) / row.capacity,
  on_kerb_percent: (100 * row.capacity_on_kerb) / row.capacity,
})

function showSummary(region) {
  const tiles = [
    ['Stellplätze am Straßenrand', number(region.capacity)],
    ['der Straßenseiten erfasst', show(region.coverage_percent, ' %')],
    ['Stellplätze je km²', number(region.density)],
    ['ganz oder halb auf dem Gehweg', number(region.capacity_on_kerb)],
    ['Stellplätze abseits der Straße', number(region.lot_capacity)],
  ]
  $('tiles').replaceChildren(
    ...tiles.map(([name, value]) =>
      element('div', {}, element('dt', { textContent: name }), element('dd', { textContent: value })),
    ),
  )
  const parts = Object.entries(MANAGEMENT.values).map(([key, [label, color]]) => {
    const value = region[MANAGEMENT.columns[key]]
    return { label, color, value, share: region.capacity ? (100 * value) / region.capacity : 0 }
  })
  $('shares').replaceChildren(
    ...parts.filter(({ value }) => value).map(({ label, color, share }) => {
      const part = element('i', { title: `${label}: ${number(share, 1)} %` })
      part.style.cssText = `flex-grow: ${share}; background: ${color}`
      return part
    }),
  )
  $('legend').replaceChildren(
    ...parts.map(({ label, color, value, share }) =>
      element('li', {}, swatch(color), `${label} `, element('b', { textContent: number(value) }), ` (${number(share, 1)} %)`),
    ),
  )
}

const swatch = (color) => {
  const node = element('i')
  node.style.background = color
  return node
}

function row(area) {
  const cell = (key, unit) => element('td', { className: 'number', textContent: show(area[key], unit) })
  // Mit Nachkommastelle, sonst stünde bei 99,6 schon 100.
  const coverage = element('td', { className: 'number meter', textContent: show(area.coverage_percent, ' %', 1) })
  coverage.style.setProperty('--share', `${area.coverage_percent ?? 0}%`)
  const name = element('td', {}, element('a', { href: mapLink(area.id), textContent: area.name, title: 'Auf der Karte zeigen' }))
  if (area.open_cells) name.append(element('small', { textContent: 'Zahlen vorläufig' }))
  return element(
    'tr',
    {},
    name,
    coverage,
    cell('capacity'),
    cell('density'),
    cell('free_percent', ' %'),
    cell('unknown_percent', ' %'),
    cell('on_kerb_percent', ' %'),
    cell('lot_capacity'),
  )
}

/** Gebiete in der Region je Ebene, einzelne Gebiete ohne Vergleich entfallen. */
function groupAreas(rows, region) {
  const levels = Object.groupBy(
    rows.filter(({ id, admin_level: level, regions }) => level && id !== region.id && regions.includes(region.name)),
    (area) => area.admin_level,
  )
  return new Map(
    Object.entries(levels)
      .filter(([, areas]) => areas.length > 1)
      .sort(([a], [b]) => a - b),
  )
}

/** Grenzen nur für die gezeigten Gebiete, in Paketen wegen der Länge der Adresse. */
async function loadShapes(areas) {
  const ids = areas.map((area) => area.relation_id)
  const parts = []
  for (let start = 0; start < ids.length; start += 100) parts.push(ids.slice(start, start + 100))
  const answers = await Promise.all(
    parts.map((part) => {
      const query = new URLSearchParams({
        filter: `relation_id IN (${part.join(',')})`,
        properties: 'id',
        limit: 1000,
      })
      return getJson(`${items('statistics')}?${query}&transform=ST_Simplify,0.0001`)
    }),
  )
  const byId = new Map(areas.map((area) => [area.id, area]))
  return answers
    .flatMap(({ features }) => features)
    .filter(({ geometry, properties }) => geometry && byId.has(properties.id))
    .map(({ geometry, properties }) => {
      const area = byId.get(properties.id)
      // NaN kennt GeoJSON nicht, fehlende Werte lassen wir weg.
      const values = Object.keys(METRICS).filter((key) => !missing(area[key])).map((key) => [key, area[key]])
      return { type: 'Feature', geometry, properties: { id: area.id, name: area.name, ...Object.fromEntries(values) } }
    })
}

function showAreas(levels, region) {
  for (const [level, areas] of levels) $('level').add(new Option(`${LEVELS[level] ?? `Ebene ${level}`} (${areas.length})`, level))
  for (const [key, { label }] of Object.entries(METRICS)) $('metric').add(new Option(label, key))
  $('areas').hidden = false

  const empty = { type: 'FeatureCollection', features: [] }
  const map = new maplibregl.Map({
    container: 'map',
    bounds: boundsOf(region.geometry),
    fitBoundsOptions: { padding: 20 },
    cooperativeGestures: true,
    locale: GERMAN,
    style: {
      version: 8,
      sources: { background, area: { type: 'geojson', data: empty, attribution } },
      layers: [
        { id: 'background', type: 'raster', source: 'background' },
        { id: 'area', type: 'fill', source: 'area', paint: { 'fill-opacity': 0.8, 'fill-color': NONE } },
        { id: 'border', type: 'line', source: 'area', paint: { 'line-color': '#fff', 'line-width': 1.5 } },
      ],
    },
  })
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }))
  const loaded = new Promise((resolve) => map.once('style.load', resolve))

  const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false })
  map.on('mousemove', 'area', ({ features, lngLat }) => {
    const { label, unit } = METRICS[$('metric').value]
    const { name, [$('metric').value]: value } = features[0].properties
    map.getCanvas().style.cursor = 'pointer'
    popup
      .setLngLat(lngLat)
      .setDOMContent(details(name, [[label, show(value, unit)]]))
      .addTo(map)
  })
  map.on('mouseleave', 'area', () => {
    map.getCanvas().style.cursor = ''
    popup.remove()
  })
  map.on('click', 'area', ({ features }) => location.assign(mapLink(features[0].properties.id)))

  async function paint() {
    const key = $('metric').value
    const { steps, unit } = METRICS[key]
    $('scale').replaceChildren(
      ...BLUES.map((color, index) => {
        const text =
          index === 0
            ? `unter ${number(steps[0])}`
            : index === steps.length
              ? `ab ${number(steps.at(-1))}`
              : `${number(steps[index - 1])} bis unter ${number(steps[index])}`
        return element('li', {}, swatch(color), text + unit)
      }),
      element('li', {}, swatch(NONE), 'keine Angabe'),
    )
    await loaded
    const scale = ['step', ['get', key], BLUES[0], ...steps.flatMap((step, index) => [step, BLUES[index + 1]])]
    map.setPaintProperty('area', 'fill-color', ['case', ['has', key], scale, NONE])
  }

  async function choose() {
    const level = $('level').value
    showTable($('head'), $('rows'), COLUMNS, levels.get(level), row)
    const features = await loadShapes(levels.get(level))
    await loaded
    // Inzwischen kann eine andere Ebene gewählt sein.
    if ($('level').value === level) map.getSource('area').setData({ type: 'FeatureCollection', features })
  }
  $('metric').addEventListener('change', paint)
  $('level').addEventListener('change', () => choose().catch(console.error))
  paint()
  return choose()
}

async function start() {
  const wanted = new URLSearchParams(location.search).get('name')
  const { regions, statistics } = await loadRegions()
  const found = regions.find(({ name }) => name === wanted)
  if (!found) {
    $('summary').textContent = 'Diese Region gibt es nicht. Oben unter „Alle Regionen“ stehen alle vorhandenen.'
    return
  }
  document.title = `${found.label} – Parkraum-Daten`
  $('title').textContent = `Parken in ${found.label}`
  if (found.calculated_at === undefined) {
    $('summary').textContent = 'Für diese Region gibt es noch keine Zahlen.'
    return
  }
  const region = withShares(found)
  const date = new Date(region.calculated_at).toLocaleDateString('de-DE')
  $('summary').replaceChildren(
    `Berechnet am ${date}${region.open_cells ? ', noch nicht vollständig, Zahlen vorläufig' : ''}. `,
    element('a', { href: mapLink(region.place), textContent: 'Auf der Karte ansehen' }),
  )
  $('content').hidden = false
  showSummary(region)
  if (region.hasFiles) $('files').replaceChildren(fileLinks(region.name))
  else $('files').textContent = 'Noch keine Dateien vorhanden.'
  $('api').href = `${items('statistics')}?id=${encodeURIComponent(region.place)}`
  const levels = groupAreas(statistics.map(withShares), { ...region, id: region.place })
  if (levels.size) await showAreas(levels, region)
}

start().catch((error) => {
  console.error(error)
  $('summary').textContent = `Die API unter ${base}api/ antwortet gerade nicht.`
})
