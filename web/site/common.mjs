// Gemeinsames von Karte und Regionenübersicht
import COLORS from './colors.mjs'
import { LngLatBounds } from './maplibre/maplibre-gl.mjs'

export const $ = (id) => document.getElementById(id)
export const base = new URL('.', location.href.split('#')[0]).href
export const items = (name) => `${base}api/collections/api.${name}/items.json`
export const number = (value, digits = 0) =>
  Number(value).toLocaleString('de-DE', { maximumFractionDigits: digits })

/** Anteil erfasster Straßenseiten, mit Nachkommastelle: Sonst stünde bei 99,6 schon 100. */
export const coverage = (percent) => (percent === undefined || percent === null ? '–' : `${number(percent, 1)} %`)

/** Tabellenzelle mit dem Anteil erfasster Straßenseiten als Balken. */
export function coverageCell(percent) {
  const cell = element('td', { className: 'number meter', textContent: coverage(percent) })
  cell.style.setProperty('--share', `${percent ?? 0}%`)
  return cell
}

/** Fläche in m² oder km², Hektar sind vielen nicht geläufig. */
export const areaSize = (m2) => (m2 < 1e5 ? `${number(m2)} m²` : `${number(m2 / 1e6, m2 < 1e7 ? 2 : 1)} km²`)

/** Anteil in ganzen Prozent, der nie fälschlich „alle“ oder „keine“ sagt. */
export function share(part, whole) {
  if (!whole) return '–'
  const percent = (100 * part) / whole
  if (percent > 99 && percent < 100) return 'über 99 %'
  if (percent > 0 && percent < 1) return 'unter 1 %'
  return `${number(percent)} %`
}

export const element = (tag, properties = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), properties)
  node.append(...children)
  return node
}

/** Klasse ohne Angabe: dunkel mit hellen Strichen, damit sie nicht nur an der Farbe erkennbar ist. */
export const DASHED = `repeating-linear-gradient(90deg, ${COLORS.dark} 0 3px, ${COLORS.white} 3px 6px) center / 100% 35% no-repeat ${COLORS.dark}`
/** Farbfeld einer Legende, wahlweise in der Form auf der Karte: `dot`, `ring`, `line` oder `dashes` */
export const swatch = (color, form = '') => {
  const node = element('i', { className: `swatch ${form}` })
  node.style.setProperty('--color', color)
  return node
}

/**
 * Inhalt eines Fensters als Dialog. Er bekommt beim Öffnen selbst den Fokus: Beim ersten Verweis würde der Browser
 * dorthin scrollen, und die Überschrift wäre nicht zu sehen.
 */
export const asDialog = (content, name) =>
  Object.assign(content, { role: 'dialog', tabIndex: -1, ariaLabel: name ?? content.querySelector('h3')?.textContent })

/** Tauscht den Inhalt eines offenen Fensters aus. Lag der Fokus darin, bleibt er dort. */
export function replaceContent(popup, content) {
  const isInside = popup.getElement().contains(document.activeElement)
  popup.setDOMContent(content)
  if (isInside) content.focus({ preventScroll: true })
}

/** Inhalt eines Popups: Überschrift und Tabelle, Zeilen ohne Wert entfallen. Eine Liste steht in eigenen Zeilen, ein Element bleibt, wie es ist. */
export const details = (title, rows, ...more) =>
  element(
    'div',
    {},
    element('h3', {}, title),
    element(
      'table',
      {},
      ...rows
        .filter(([, value]) => value !== undefined && value !== null && value !== '' && value.length !== 0)
        .map(([name, value]) =>
          element(
            'tr',
            {},
            element('th', { scope: 'row', textContent: name }),
            element('td', {}, ...[value].flat().map((part) => (part instanceof Node ? part : element('div', { textContent: part })))),
          ),
        ),
    ),
    ...more,
  )

export async function getJson(url, options) {
  const response = await fetch(url, options)
  if (!response.ok) throw new Error(`${response.status} ${url}`)
  return response.json()
}

// Namen von Regionen sind klein geschrieben: bad_stadt
export const titled = (name) =>
  name.replaceAll('_', '-').replace(/(^|-)./g, (start) => start.toUpperCase())

export const extent = (points) => points.reduce((bounds, point) => bounds.extend(point), new LngLatBounds())

/** Ausdehnung der größten Teilfläche: Zu Hamburg gehört eine Insel in der Nordsee. */
export function boundsOf(geometry) {
  const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates
  const size = (bounds) => (bounds.getEast() - bounds.getWest()) * (bounds.getNorth() - bounds.getSouth())
  return polygons
    .map(([ring]) => extent(ring))
    .reduce((largest, bounds) => (size(bounds) > size(largest) ? bounds : largest))
}

/** Prüft Punkte gegen eine Fläche, auch mit Löchern: Innen kreuzt ein Strahl die Ränder ungerade oft. */
export function within(geometry) {
  const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates
  const rings = polygons.flat().map((ring) => ({ ring, bounds: extent(ring) }))
  return ({ geometry: { coordinates: [x, y] } }) => {
    let inside = false
    for (const { ring, bounds } of rings) {
      if (x < bounds.getWest() || x > bounds.getEast() || y < bounds.getSouth() || y > bounds.getNorth()) continue
      for (let index = 0, last = ring.length - 1; index < ring.length; last = index++) {
        const [x1, y1] = ring[index]
        const [x2, y2] = ring[last]
        if (y1 > y !== y2 > y && x < ((x2 - x1) * (y - y1)) / (y2 - y1) + x1) inside = !inside
      }
    }
    return inside
  }
}

export const background = {
  type: 'raster',
  tileSize: 256,
  maxzoom: 18,
  tiles: [
    'https://sgx.geodatenzentrum.de/wmts_basemapde/tile/1.0.0/de_basemapde_web_raster_grau/default/GLOBAL_WEBMERCATOR/{z}/{y}/{x}.png',
  ],
  attribution: '© <a href="https://basemap.de">basemap.de</a> / BKG, CC BY 4.0',
}

// Gehört an jede Quelle mit unseren Daten, auch an Grenzen und Straßen.
export const attribution =
  'Parkraum und Grenzen © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, ODbL'

/** Angaben für heruntergeladene Dateien, wie in den Exporten. */
export const source = {
  attribution: '© OpenStreetMap-Mitwirkende, https://www.openstreetmap.org/copyright',
  license: 'Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/',
}

// MapLibre beschriftet seine Knöpfe sonst englisch.
export const GERMAN = {
  'AttributionControl.ToggleAttribution': 'Quellen ein- oder ausblenden',
  'FullscreenControl.Enter': 'Vollbild',
  'FullscreenControl.Exit': 'Vollbild beenden',
  'GeolocateControl.FindMyLocation': 'Meinen Standort zeigen',
  'GeolocateControl.LocationNotAvailable': 'Standort nicht verfügbar',
  'Map.Title': 'Karte',
  'NavigationControl.ResetBearing': 'Klicken: nach Norden ausrichten, Ziehen: drehen',
  'NavigationControl.ZoomIn': 'Vergrößern',
  'NavigationControl.ZoomOut': 'Verkleinern',
  'Popup.Close': 'Schließen',
  'CooperativeGesturesHandler.WindowsHelpText': 'Zum Zoomen Strg gedrückt halten',
  'CooperativeGesturesHandler.MacHelpText': 'Zum Zoomen ⌘ gedrückt halten',
  'CooperativeGesturesHandler.MobileHelpText': 'Karte mit zwei Fingern bewegen',
}

export const NONE = COLORS.none
export const MANAGEMENT = {
  label: 'Bewirtschaftung',
  values: {
    free: ['kostenlos', COLORS.green],
    paid: ['mit Parkschein', COLORS.red],
    mixed: ['Parkschein oder Bewohnerausweis', COLORS.yellow],
    residents: ['nur Bewohner', COLORS.purple],
    reserved: ['reserviert oder Halteverbot', COLORS.blue],
    other: ['Regelung nicht bekannt', DASHED],
  },
  columns: {
    free: 'capacity_rule_free',
    paid: 'capacity_rule_paid',
    mixed: 'capacity_rule_mixed',
    residents: 'capacity_rule_residents',
    reserved: 'capacity_rule_reserved',
    other: 'capacity_rule_unknown',
  },
}

// Einschränkungen aus `restrictions` und `restrictions_temporary`
export const RESTRICTIONS = {
  no_parking: 'eingeschränktes Halteverbot',
  no_standing: 'Halten nur zum Ein- und Aussteigen',
  no_stopping: 'absolutes Halteverbot',
}
export const LIMITS = {
  loading: 'Ladezone',
  charging: 'nur zum Laden von Elektroautos',
  disabled: 'Behindertenparkplatz',
  disabled_private: 'Behindertenparkplatz',
  taxi: 'nur Taxis',
  car_sharing: 'nur Carsharing',
  time_limited: 'Höchstparkdauer',
  vehicle_restriction: 'nur bestimmte Fahrzeuge',
  access_restriction: 'nur bestimmte Nutzer',
  ...RESTRICTIONS,
}

export const moment = (value) => new Date(value).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })

/** Stand der OSM-Daten und Zeitpunkt der Kennzahlen aus einer Zeile von api.statistics, leer ohne Kennzahlen. */
export const dataDates = ({ osm_timestamp: osm, calculated_at: calculated } = {}) =>
  [osm && `OSM-Datenstand: ${moment(osm)}`, calculated && `Kennzahlen berechnet: ${moment(calculated)}`].filter(Boolean).join(' · ')

export const regionPage = (name) => `region.html?name=${encodeURIComponent(name)}`

/** Alle Regionen mit Namen, Kennzahlen und Grenze. Mit `areas` auch die Zahlen aller Gebiete darin. */
export async function loadRegions({ areas = false } = {}) {
  const only = areas ? '' : '&filter=admin_level%20IS%20NULL'
  const [regions, statistics, exported] = await Promise.all([
    getJson(`${items('region')}?limit=1000&transform=ST_Simplify,0.0005`),
    getJson(`${items('statistics')}?limit=10000&transform=ST_PointOnSurface${only}`),
    // Vor dem ersten Lauf der Downloads fehlt die Datei.
    getJson('export/exports.json').catch(() => ({ regions: { region: [] } })),
  ])
  const byId = new Map(statistics.features.map(({ properties }) => [properties.id, properties]))
  const labels = new Map(exported.regions.region.map(({ name, label }) => [name, label]))
  const list = regions.features
    .filter(({ geometry }) => geometry)
    .map(({ geometry, properties: { name, source } }) => {
      const relation = source.replace('relation ', 'relation/')
      const numbers = byId.get(`region/${name}`) ?? {}
      return {
        ...numbers,
        name,
        geometry,
        label: labels.get(name) ?? byId.get(relation)?.name ?? titled(name),
        // Die Verwaltungsgrenze hat den besseren Namen als die Region.
        place: byId.has(relation) ? relation : byId.has(`region/${name}`) && `region/${name}`,
        hasFiles: labels.has(name),
      }
    })
  return { regions: list, statistics: statistics.features.map(({ properties }) => properties) }
}

/** Tabelle zum Sortieren, `row` baut eine Zeile. */
export function showTable(head, body, columns, list, row, start = { key: 'label', descending: false }) {
  let sorted = start
  const heads = columns.map(({ key, title, numeric }) => {
    if (!key) return element('th', { scope: 'col', textContent: title })
    const button = element('button', { type: 'button', textContent: title })
    button.addEventListener('click', () => {
      // Zahlen zuerst mit der größten
      const descending = sorted.key === key ? !sorted.descending : Boolean(numeric)
      sorted = { key, descending }
      draw()
    })
    return element('th', { scope: 'col', className: numeric ? 'number' : '' }, button)
  })
  head.replaceChildren(...heads)
  function draw() {
    const { key, descending } = sorted
    const order = (a, b) =>
      typeof a === 'string' ? a.localeCompare(b, 'de', { sensitivity: 'base' }) : a - b
    const missing = (value) => value === undefined || Number.isNaN(value)
    const rows = list.toSorted((a, b) => {
      // Ohne Zahlen immer ans Ende
      if (missing(a[key]) || missing(b[key])) return missing(a[key]) - missing(b[key])
      return order(a[key], b[key]) * (descending ? -1 : 1)
    })
    body.replaceChildren(...rows.map(row))
    columns.forEach(({ key: column }, index) => {
      if (column === key) heads[index].ariaSort = descending ? 'descending' : 'ascending'
      else heads[index].ariaSort = null
    })
  }
  draw()
}
