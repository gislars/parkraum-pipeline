import * as maplibregl from './maplibre/maplibre-gl.mjs'
import COLORS from './colors.mjs'
import {
  $, GERMAN, MANAGEMENT, NONE, areaSize, asDialog, attribution, background, boundsOf, coverage, coverageCell, details, element, getJson, items, loadRegions,
  number, share, showTable, swatch,
} from './common.mjs'
import { showHistory } from './history.mjs'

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
const BLUES = COLORS.scale
const METRICS = {
  coverage_percent: { label: 'Anteil erfasst', unit: ' %', digits: 1, steps: [25, 50, 75, 90] },
  per_kerb_km: { label: 'Stellplätze je km erfasster Straßenseite', unit: '', steps: [60, 80, 100, 120] },
  free_percent: { label: 'Anteil kostenlos, soweit bekannt', unit: ' %', steps: [25, 50, 75, 90] },
  on_kerb_percent: { label: 'Anteil ganz oder halb auf dem Gehweg', unit: ' %', steps: [5, 10, 20, 40] },
}
const COLUMNS = [
  { key: 'label', title: 'Gebiet' },
  { key: 'coverage_percent', title: 'erfasst', numeric: true },
  { key: 'capacity', title: 'Stellplätze', numeric: true },
  { key: 'per_kerb_km', title: 'je km erfasster Straßenseite', numeric: true },
  { key: 'on_kerb_percent', title: 'auf dem Gehweg', numeric: true },
]
const mapLink = (id) => `karte.html?gebiet=${encodeURIComponent(id)}`
// Den Anteil erfasster Straßenseiten zeigt die Karte immer, alles andere nur bei genug Daten.
const hides = (key) => key !== 'coverage_percent'
const missing = (value) => value === undefined || Number.isNaN(value)
const show = (value, unit = '', digits = 0) => (missing(value) ? '–' : `${number(value, digits)}${unit}`)

const withShares = (row) => ({ ...withCoverage(row), ...(row.is_comparable === false ? {} : shares(row)) })
const withCoverage = (row) => ({
  ...row,
  label: row.label ?? row.name,
  coverage_percent: row.coverage_percent ?? undefined,
})
/** Nur bei genug Daten, sonst lüden die Werte zu falschen Vergleichen ein. */
const shares = (row) => ({
  // Anders als die Fläche zählt die Straßenseite weder Wald noch Wasser mit.
  per_kerb_km: row.kerb_recorded_km ? row.capacity / row.kerb_recorded_km : undefined,
  // Plätze mit unklarer Bewirtschaftung würden den Anteil verfälschen.
  free_percent: (100 * row.capacity_rule_free) / (row.capacity - row.capacity_rule_unknown),
  on_kerb_percent: (100 * row.capacity_on_kerb) / row.capacity,
})

const SPECIAL = [
  ['Behindertenparkplätze', 'capacity_disabled'],
  ['Ladezonen', 'capacity_loading'],
  ['Laden von Elektroautos', 'capacity_charging'],
  ['Carsharing', 'capacity_car_sharing'],
]

/** Balken mit Anteilen und Legende. */
function showShares(id, values) {
  const total = values.reduce((sum, { value }) => sum + value, 0)
  const parts = values.map((part) => ({ ...part, share: total ? (100 * part.value) / total : 0, percent: share(part.value, total) }))
  $(id).replaceChildren(
    ...parts.filter(({ value }) => value).map(({ label, color, share, percent }) => {
      const part = element('i', { title: `${label}: ${percent}` })
      part.style.cssText = `flex-grow: ${share}; background: ${color}`
      return part
    }),
  )
  $(`${id}-legend`).replaceChildren(
    ...parts.map(({ label, color, value, percent }) =>
      element('li', {}, swatch(color), `${label} `, element('b', { textContent: percent }), ` (${number(value)})`),
    ),
  )
}

function showTiles(id, tiles) {
  $(id).replaceChildren(
    ...tiles.map(([name, value, note]) =>
      element(
        'div',
        {},
        element('dt', {}, name, note ? element('small', { textContent: note }) : ''),
        element('dd', { textContent: value }),
      ),
    ),
  )
}

function showSummary(region) {
  const recorded = coverage(region.coverage_percent)
  const enough = region.is_comparable !== false
  $('coverage').className = enough ? 'muted' : 'warning'
  $('coverage').textContent = enough
    ? `${recorded} der Straßenseiten sind erfasst.`
    : `Nur ${recorded} der Straßenseiten sind erfasst. Alle Zahlen gelten für diesen Teil, insgesamt gibt es mehr Stellplätze.`
  showTiles('tiles', [
    [
      `Stellplätze am Straßenrand${enough ? '' : ', bisher erfasst'}`,
      number(region.capacity),
      region.capacity && `${share(region.capacity_estimated, region.capacity)} berechnet`,
    ],
    ['Platzbedarf dieser Stellplätze', areaSize(region.capacity_area_m2), 'berechnet'],
    [
      'davon ganz oder halb auf dem Gehweg',
      share(region.capacity_on_kerb, region.capacity),
      region.capacity && `${number(region.capacity_on_kerb)} Stellplätze, ohne Falschparker`,
    ],
  ])
  showShares(
    'management',
    Object.entries(MANAGEMENT.values).map(([key, [label, color]]) => ({ label, color, value: region[MANAGEMENT.columns[key]] })),
  )
  $('special').replaceChildren(
    ...SPECIAL.map(([label, key]) => element('li', {}, `${label} `, element('b', { textContent: number(region[key]) }))),
  )
  $('lots').textContent = region.lot_capacity
    ? `Dazu kommen ${number(region.lot_capacity)} Stellplätze abseits der Straße, etwa auf Parkplätzen und in Garagen. ${share(region.lot_capacity_estimated, region.lot_capacity)} davon sind berechnet.`
    : ''
}

function row(area, derived) {
  const cell = (key, unit) => element('td', { className: 'number', textContent: show(area[key], unit) })
  const name = element('td', {}, element('a', { href: mapLink(area.id), textContent: area.name, title: 'Auf der Karte zeigen' }))
  if (area.open_cells) name.append(element('small', { textContent: 'Zahlen vorläufig' }))
  return element(
    'tr',
    {},
    name,
    coverageCell(area.coverage_percent),
    cell('capacity'),
    ...(derived ? [cell('per_kerb_km'), cell('on_kerb_percent', ' %')] : []),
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

/** Tabelle und Kennzahlen bleiben stehen, wenn nur die Karte scheitert. */
function mapFailed(error) {
  console.error(error)
  $('map-note').hidden = false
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
        { id: 'border', type: 'line', source: 'area', paint: { 'line-color': COLORS.white, 'line-width': 1.5 } },
      ],
    },
  })
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }))
  const loaded = new Promise((resolve) => map.once('style.load', resolve))

  const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false })
  function areaDetails(area, ...more) {
    const key = $('metric').value
    const { label, unit, digits } = METRICS[key]
    const { name, is_comparable: comparable, coverage_percent: recorded, [key]: value } = area
    const rows = [[label, show(value, unit, digits)]]
    if (hides(key)) rows.push(['erfasst', `${coverage(recorded)}${comparable ? '' : ', zu wenig für Vergleiche'}`])
    return details(name, rows, ...more)
  }
  // Angetippt bleibt das Fenster offen, auf dem Handy gibt es kein Darüberfahren.
  const chosen = new maplibregl.Popup({ focusAfterOpen: false })
  chosen.on('close', () => {
    if (document.activeElement === document.body) map.getCanvas().focus({ preventScroll: true })
  })
  addEventListener('keydown', ({ key }) => key === 'Escape' && chosen.remove())
  map.on('mousemove', 'area', ({ features, lngLat }) => {
    map.getCanvas().style.cursor = 'pointer'
    if (!chosen.isOpen()) popup.setLngLat(lngLat).setDOMContent(areaDetails(features[0].properties)).addTo(map)
  })
  map.on('mouseleave', 'area', () => {
    map.getCanvas().style.cursor = ''
    popup.remove()
  })
  map.on('click', 'area', ({ features, lngLat }) => {
    popup.remove()
    const link = element('a', { href: mapLink(features[0].properties.id), textContent: 'Auf der Karte ansehen' })
    const content = asDialog(areaDetails(features[0].properties, link))
    chosen.setLngLat(lngLat).setDOMContent(content).addTo(map)
    content.focus({ preventScroll: true })
  })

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
    chosen.remove()
    // Ohne ein Gebiet mit genug Daten gibt es außer der Erfassung nichts zu vergleichen.
    const derived = levels.get(level).some((area) => area.is_comparable !== false)
    $('metrics').hidden = !derived
    if (!derived && hides($('metric').value)) {
      $('metric').value = 'coverage_percent'
      paint()
    }
    showTable($('head'), $('rows'), derived ? COLUMNS : COLUMNS.slice(0, 3), levels.get(level), (area) => row(area, derived))
    const features = await loadShapes(levels.get(level))
    await loaded
    // Inzwischen kann eine andere Ebene gewählt sein.
    if ($('level').value === level) map.getSource('area').setData({ type: 'FeatureCollection', features })
  }
  $('metric').addEventListener('change', paint)
  $('level').addEventListener('change', () => choose().catch(mapFailed))
  paint()
  return choose()
}

/** Größe zum Einschätzen, ob sich das Laden lohnt. */
function fileSize(bytes) {
  const [size, unit] = bytes < 1e6 ? [bytes / 1e3, 'KB'] : [bytes / 1e6, 'MB']
  return `${number(size, size < 10 ? 1 : 0)} ${unit}`
}

function fileTable(region, files) {
  const head = element('tr', {},
    element('th', { scope: 'col', textContent: 'Datei' }),
    element('th', { scope: 'col', textContent: 'Inhalt' }),
    element('th', { scope: 'col', className: 'number', textContent: 'Größe' }))
  const rows = files.map(({ name, text, bytes }) => element('tr', {},
    element('td', {}, element('a', { href: `export/${region.name}/${name}` },
      // Auf schmalen Bildschirmen brechen lange Namen nach einem Unterstrich um.
      ...name.split(/(?<=_)/).flatMap((part) => [part, element('wbr')]))),
    element('td', { textContent: text }),
    element('td', { className: 'number', textContent: fileSize(bytes) })))
  return element('div', { className: 'table' },
    element('table', {}, element('thead', {}, head), element('tbody', {}, ...rows)))
}

/** Alle Dateien der Region. Die Daten stehen offen da, der Rest ist eingeklappt. */
async function showFiles(region) {
  const listing = await getJson(`export/${region.name}/files.json`)
  const [data, ...others] = listing.sections
  const time = (value) => new Date(value).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })
  const dates = [`Dateien erstellt: ${time(listing.created_at)}`]
  if (listing.osm_timestamp) dates.unshift(`OSM-Datenstand: ${time(listing.osm_timestamp)}`)
  $('files').replaceChildren(
    fileTable(region, data.files),
    ...others.map(({ title, files }) => element('details', {},
      element('summary', { textContent: title }), fileTable(region, files))),
    element('p', { className: 'muted', textContent: dates.join(' · ') }),
  )
}

async function start() {
  const wanted = new URLSearchParams(location.search).get('name')
  const { regions, statistics } = await loadRegions({ areas: true })
  const found = regions.find(({ name }) => name === wanted)
  if (!found) {
    $('summary').textContent = 'Diese Region gibt es nicht. Oben unter „Regionen“ stehen alle vorhandenen.'
    return
  }
  document.title = `${found.label} – Parkraum`
  $('title').textContent = `Parken in ${found.label}`
  if (found.calculated_at === undefined) {
    $('summary').textContent = 'Für diese Region gibt es noch keine Zahlen.'
    return
  }
  const region = withShares(found)
  const osmDate = region.osm_timestamp && new Date(region.osm_timestamp).toLocaleDateString('de-DE')
  $('summary').replaceChildren(
    osmDate ? `Stand: ${osmDate}. ` : '',
    region.open_cells ? 'Noch nicht vollständig berechnet, Zahlen vorläufig. ' : '',
    element('a', { href: mapLink(region.place), textContent: 'Auf der Karte ansehen' }),
    ' · ',
    element('a', { href: './#berechnung', textContent: 'Berechnung' }),
  )
  $('content').hidden = false
  showSummary(region)
  if (region.hasFiles) {
    showFiles(region).catch((error) => {
      console.error(error)
      $('files').textContent = 'Die Liste der Dateien lässt sich gerade nicht laden.'
    })
  } else $('files').textContent = 'Noch keine Dateien vorhanden.'
  // Ältere Downloads enthalten noch keinen Verlauf, dann fehlt nur dieser Abschnitt.
  if (region.hasFiles) showHistory(region, LEVELS).catch(console.error)
  const levels = groupAreas(statistics.map(withShares), { ...region, id: region.place })
  if (levels.size) {
    try {
      await showAreas(levels, region)
    } catch (error) {
      mapFailed(error)
    }
  }
}

start().catch((error) => {
  console.error(error)
  $('summary').textContent = 'Die Zahlen lassen sich gerade nicht laden. Bitte später noch einmal versuchen.'
})
