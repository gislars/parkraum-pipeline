import * as maplibregl from './maplibre/maplibre-gl.mjs'
import {
  $, GERMAN, MANAGEMENT, NONE, attribution, background, base, boundsOf, coverage, details, element, fileLinks, getJson, items, loadRegions,
  number, share, showTable,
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
  coverage_percent: { label: 'Anteil erfasst', unit: ' %', digits: 1, steps: [25, 50, 75, 90] },
  per_kerb_km: { label: 'Stellplätze je km erfasster Straßenseite', unit: '', steps: [60, 80, 100, 120] },
  density: { label: 'Stellplätze je km² Gebietsfläche', unit: '', steps: [500, 1000, 2000, 3000] },
  free_percent: { label: 'Anteil kostenlos, soweit bekannt', unit: ' %', steps: [25, 50, 75, 90] },
  unknown_percent: { label: 'Anteil ohne eindeutige Bewirtschaftung', unit: ' %', steps: [5, 10, 20, 40] },
  on_kerb_percent: { label: 'Anteil ganz oder halb auf dem Gehweg', unit: ' %', steps: [5, 10, 20, 40] },
}
const COLUMNS = [
  { key: 'label', title: 'Gebiet' },
  { key: 'coverage_percent', title: 'erfasst', numeric: true },
  { key: 'capacity', title: 'Stellplätze', numeric: true },
  { key: 'per_kerb_km', title: 'je km Straßenseite**', numeric: true },
  { key: 'density', title: 'je km²', numeric: true },
  { key: 'free_percent', title: 'kostenlos*', numeric: true },
  { key: 'unknown_percent', title: 'Bewirtschaftung unklar', numeric: true },
  { key: 'on_kerb_percent', title: 'ganz oder halb auf dem Gehweg', numeric: true },
  { key: 'lot_capacity', title: 'abseits der Straße', numeric: true },
]
const mapLink = (id) => `./?gebiet=${encodeURIComponent(id)}`
// Den Anteil erfasster Straßenseiten zeigt die Karte immer, alles andere nur bei genug Daten.
const hides = (key) => key !== 'coverage_percent'
const missing = (value) => value === undefined || Number.isNaN(value)
const show = (value, unit = '', digits = 0) => (missing(value) ? '–' : `${number(value, digits)}${unit}`)

const withShares = (row) => ({
  ...row,
  label: row.label ?? row.name,
  coverage_percent: row.coverage_percent ?? undefined,
  // Anders als die Fläche zählt die Straßenseite weder Wald noch Wasser mit.
  per_kerb_km: row.kerb_recorded_km ? row.capacity / row.kerb_recorded_km : undefined,
  density: row.capacity / row.area_km2,
  // Plätze mit unklarer Bewirtschaftung würden den Anteil verfälschen.
  free_percent: (100 * row.capacity_rule_free) / (row.capacity - row.capacity_rule_unknown),
  unknown_percent: (100 * row.capacity_rule_unknown) / row.capacity,
  on_kerb_percent: (100 * row.capacity_on_kerb) / row.capacity,
})

const KERB = [
  ['Parken am Straßenrand', 'kerb_parking_km', '#0b5cad'],
  ['Parken auf eigenen Flächen', 'kerb_separate_km', '#7fb2e5'],
  ['kein Parken', 'kerb_no_parking_km', '#c2410c'],
  ['nicht erfasst', 'kerb_unknown_km', NONE],
]
const SPECIAL = [
  ['Behindertenparkplätze', 'capacity_disabled'],
  ['Ladezonen', 'capacity_loading'],
  ['Laden von Elektroautos', 'capacity_charging'],
  ['Carsharing', 'capacity_car_sharing'],
  ['nur zeitweise Ladezone', 'capacity_loading_temporary'],
  ['insgesamt nur zeitweise eingeschränkt', 'capacity_restricted_temporary'],
]

/** Balken mit Anteilen und Legende. */
function showShares(id, values, unit = '') {
  const total = values.reduce((sum, { value }) => sum + value, 0)
  const parts = values.map((part) => ({ ...part, share: total ? (100 * part.value) / total : 0 }))
  $(id).replaceChildren(
    ...parts.filter(({ value }) => value).map(({ label, color, share }) => {
      const part = element('i', { title: `${label}: ${number(share, 1)} %` })
      part.style.cssText = `flex-grow: ${share}; background: ${color}`
      return part
    }),
  )
  $(`${id}-legend`).replaceChildren(
    ...parts.map(({ label, color, value, share }) =>
      element('li', {}, swatch(color), `${label} `, element('b', { textContent: number(value, unit ? 1 : 0) + unit }), ` (${number(share, 1)} %)`),
    ),
  )
}

function showSummary(region) {
  const tiles = [
    [
      'Stellplätze am Straßenrand',
      number(region.capacity),
      region.capacity &&
        `${share(region.capacity_estimated, region.capacity)} aus der Länge geschätzt, ${share(region.capacity_public, region.capacity)} öffentlich zugänglich`,
    ],
    ['der Straßenseiten erfasst', coverage(region.coverage_percent)],
    ['Stellplätze je km erfasster Straßenseite', show(region.per_kerb_km)],
    ['Stellplätze je km² Gebietsfläche', show(region.density)],
    ['ganz oder halb auf dem Gehweg', number(region.capacity_on_kerb)],
    [
      'Fläche der Stellplätze am Straßenrand',
      `${number(region.capacity_area_m2 / 1e4)} ha`,
      `geschätzt, ${number(region.capacity_area_m2 / 1e4 / region.area_km2, 1)} % des Gebiets`,
    ],
    [
      'Stellplätze abseits der Straße',
      number(region.lot_capacity),
      region.lot_capacity &&
        `${share(region.lot_capacity_estimated, region.lot_capacity)} geschätzt, ${share(region.lot_capacity_public, region.lot_capacity)} als öffentlich ausgewiesen`,
    ],
  ]
  $('tiles').replaceChildren(
    ...tiles.map(([name, value, note]) =>
      element(
        'div',
        {},
        element('dt', {}, name, note ? element('small', { textContent: note }) : ''),
        element('dd', { textContent: value }),
      ),
    ),
  )
  showShares(
    'management',
    Object.entries(MANAGEMENT.values).map(([key, [label, color]]) => ({ label, color, value: region[MANAGEMENT.columns[key]] })),
  )
  showShares('kerb', KERB.map(([label, key, color]) => ({ label, color, value: region[key] })), ' km')
  $('special').replaceChildren(
    ...SPECIAL.map(([label, key]) => element('li', {}, `${label} `, element('b', { textContent: number(region[key]) }))),
  )
}

const swatch = (color) => {
  const node = element('i')
  node.style.background = color
  return node
}

function row(area) {
  const cell = (key, unit) => element('td', { className: 'number', textContent: show(area[key], unit) })
  const meter = element('td', { className: 'number meter', textContent: coverage(area.coverage_percent) })
  meter.style.setProperty('--share', `${area.coverage_percent ?? 0}%`)
  const name = element('td', {}, element('a', { href: mapLink(area.id), textContent: area.name, title: 'Auf der Karte zeigen' }))
  if (area.open_cells) name.append(element('small', { textContent: 'Zahlen vorläufig' }))
  if (area.is_comparable === false) name.append(element('small', { textContent: 'zu wenig erfasst für Vergleiche' }))
  return element(
    'tr',
    {},
    name,
    meter,
    cell('capacity'),
    cell('per_kerb_km'),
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
      return { type: 'Feature', geometry, properties: { id: area.id, name: area.name, is_comparable: area.is_comparable !== false, ...Object.fromEntries(values) } }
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
    const key = $('metric').value
    const { label, unit, digits } = METRICS[key]
    const { name, is_comparable: comparable, coverage_percent: recorded, [key]: value } = features[0].properties
    const rows = [[label, show(value, unit, digits)]]
    if (hides(key)) rows.push(['erfasst', `${coverage(recorded)}${comparable ? '' : ', zu wenig für Vergleiche'}`])
    map.getCanvas().style.cursor = 'pointer'
    popup
      .setLngLat(lngLat)
      .setDOMContent(details(name, rows))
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
      element('li', {}, swatch(NONE), hides(key) ? 'zu wenig erfasst oder keine Angabe' : 'keine Angabe'),
    )
    await loaded
    const scale = ['step', ['get', key], BLUES[0], ...steps.flatMap((step, index) => [step, BLUES[index + 1]])]
    const shown = hides(key) ? ['all', ['has', key], ['get', 'is_comparable']] : ['has', key]
    map.setPaintProperty('area', 'fill-color', ['case', shown, scale, NONE])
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
  const osmDate = region.osm_timestamp && new Date(region.osm_timestamp).toLocaleDateString('de-DE')
  $('summary').replaceChildren(
    `Berechnet am ${date}${osmDate ? ` aus OSM-Daten vom ${osmDate}` : ''}${region.open_cells ? ', noch nicht vollständig, Zahlen vorläufig' : ''}. `,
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
