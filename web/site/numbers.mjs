// Stellplatzzahlen als Beschriftung in der Ansicht „Stellplätze je Straße“
import { linesOf } from './beside.mjs'
import COLORS from './colors.mjs'
import { $, attribution, element, getJson, items, number } from './common.mjs'

const NOTHING = { type: 'FeatureCollection', features: [] }
const GARAGES = ['underground', 'multi_storey', 'rooftop']
const STREETS_FROM = 15
const LAYERS_FROM = 16
const LIMIT = 10000
const DELAY = 300 // Millisekunden nach der letzten Bewegung, wie beim Zählen in app.mjs
const MARGIN = 0.25 // So viel mehr als der Ausschnitt wird geladen, damit kleine Bewegungen nichts anfragen.
const NEAR_M = 1 // Abstand einer Einfahrt zum Rand ihrer Garage, wie im Fenster der Karte

const BESIDE_M = 40 // So weit liegen zwei Fahrbahnen höchstens auseinander, wie `carriageway_gap_m` in parameters.toml.

const FEW = 5 // Kleinere Parkflächen verschwänden unter ihrer Zahl, die erscheint deshalb erst ab `FEW_FROM`.
const FEW_FROM = 18

// Weiter hinten liegt weiter oben und bekommt bei Platzmangel den Vorrang.
const LABELS = {
  parking_area: { color: COLORS.parking_area_border, from: 17, text: 'davon auf dieser Parkfläche' },
  parking_lot: { color: COLORS.parking_lot_border, from: LAYERS_FROM, text: 'Parkplatz oder Garage' },
  parking_entrance: { color: COLORS.parking_entrance, from: LAYERS_FROM, text: 'Einfahrt: Plätze der ganzen Garage' },
  street_section: { color: COLORS.text, from: STREETS_FROM, text: 'Straßenabschnitt, beide Seiten' },
}
const NAMES = ['street_section', 'parking_area', 'parking_lot', 'parking_entrance'] // Reihenfolge der Legende
const idOf = (key) => `number_${key}`

const FILTERS = {
  // Unter der Zahl soll noch Linie zu sehen sein, das sind je Zoomstufe rund 60 Pixel.
  street_section: ['>=', ['get', 'length_m'], ['step', ['zoom'], 100, 16, 50, 17, 20]],
  parking_area: ['>=', ['get', 'count'], ['step', ['zoom'], FEW, FEW_FROM, 0]],
}

/** Punkt in der Mitte einer Linie, dazu ihre Länge in Grad */
function middleOf(line) {
  const squeeze = Math.cos((line[0][1] * Math.PI) / 180)
  const lengths = line.slice(1).map(([x, y], index) => Math.hypot((x - line[index][0]) * squeeze, y - line[index][1]))
  const length = lengths.reduce((sum, each) => sum + each, 0)
  let rest = length / 2
  const index = Math.max(0, lengths.findIndex((each) => (rest -= each) <= 0))
  const part = lengths[index] ? 1 + rest / lengths[index] : 0
  return { length, point: [0, 1].map((axis) => line[index][axis] + part * (line[index + 1][axis] - line[index][axis])) }
}

/** Mitte eines Abschnitts, zwischen zwei Fahrbahnen, wenn die beiden längsten Linien nebeneinander liegen */
function centreOf(geometry, isDual) {
  const [{ point }, second] = linesOf(geometry).map(middleOf).sort((a, b) => b.length - a.length)
  if (!isDual || !second) return point
  const [x, y] = [0, 1].map((axis) => second.point[axis] - point[axis])
  // Hintereinander liegende Stücke hätten ihre Mitte in Kurven neben der Straße.
  if (Math.hypot(x * Math.cos((point[1] * Math.PI) / 180), y) * 111320 > BESIDE_M) return point
  return [point[0] + x / 2, point[1] + y / 2]
}

/** Liegt der Punkt in der Fläche oder höchstens `NEAR_M` von ihrem Rand? */
function touches([x, y], { type, coordinates }) {
  if (!type.endsWith('Polygon')) return false
  const [toX, toY] = [111320 * Math.cos((y * Math.PI) / 180), 111320]
  let inside = false
  for (const ring of (type === 'Polygon' ? [coordinates] : coordinates).flat()) {
    for (let index = 1; index < ring.length; index++) {
      const [ax, ay, bx, by] = [ring[index - 1], ring[index]].flatMap(([lng, lat]) => [(lng - x) * toX, (lat - y) * toY])
      const [dx, dy] = [bx - ax, by - ay]
      const part = Math.min(1, Math.max(0, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)))
      if (Math.hypot(ax + part * dx, ay + part * dy) <= NEAR_M) return true
      if (ay > 0 !== by > 0 && ax - (ay * dx) / dy > 0) inside = !inside
    }
  }
  return inside
}

async function load(name, box, signal, more) {
  const url = new URL(items(name))
  url.search = new URLSearchParams({ bbox: box.map((value) => value.toFixed(5)), limit: LIMIT, ...more })
  const { features } = await getJson(url, { signal })
  if (features.length >= LIMIT) throw new Error(`${name}: zu viele Objekte im Ausschnitt`)
  return features
}

const labelled = (features, count) => features
  .map(({ geometry, properties }) => ({ type: 'Feature', geometry, properties: count(properties, geometry) }))
  .filter(({ properties }) => properties.count)
  .map((feature) => ({ ...feature, properties: { ...feature.properties, text: number(feature.properties.count) } }))

/** Zahlen einer Ebene im Rechteck `box` */
async function numbersIn(name, box, signal) {
  if (name === 'street_section') {
    const properties = 'capacity,coverage_percent,length_m,is_dual_carriageway'
    const features = (await load(name, box, signal, { properties, filter: 'capacity > 0' }))
      // Lückenhaft erfasste Abschnitte bleiben ohne Zahl, sie wäre zu niedrig.
      .filter(({ properties: { coverage_percent: percent } }) => (percent ?? 100) >= 100)
      .map(({ geometry, properties: p }) =>
        ({ geometry: { type: 'Point', coordinates: centreOf(geometry, p.is_dual_carriageway) }, properties: p }))
    return labelled(features, ({ capacity, length_m }) => ({ count: capacity, length_m }))
  }
  if (name !== 'parking_entrance') {
    // Punkte statt Flächen aus den Kacheln: Dort sind Flächen am Kachelrand zerteilt und bekämen zwei Zahlen.
    const features = await load(name, box, signal, { properties: 'capacity', transform: 'ST_PointOnSurface' })
    return labelled(features, ({ capacity }) => ({ count: capacity }))
  }
  const [entrances, garages] = await Promise.all([
    load(name, box, signal, { properties: 'kind,capacity_tagged' }),
    load('parking_lot', box, signal, { properties: 'id,kind,capacity', filter: `kind IN (${GARAGES.map((kind) => `'${kind}'`)})` }),
  ])
  garages.sort((a, b) => a.properties.id - b.properties.id)
  // Wie im Fenster der Einfahrt: Die eingezeichnete Garage geht vor.
  return labelled(entrances, ({ kind, capacity_tagged: tagged }, { coordinates }) => {
    const garage = garages.find(({ properties, geometry }) => (!kind || kind === properties.kind) && touches(coordinates, geometry))
    return { count: garage ? garage.properties.capacity : tagged, is_drawn: Boolean(garage) }
  })
}

/** `isOn`: Die Karte zeigt die Straßen, `isLayerOn(name)`: Ebene angekreuzt, `changed`: Schalter umgelegt */
export function streetNumbers({ map, isOn, isLayerOn, changed }) {
  const box = $('numbers')
  const loadedBoxes = {} // je Ebene das Rechteck, dessen Zahlen auf der Karte liegen
  let isReady = false
  let running
  let timer

  const isShown = (name) => isReady && isOn() && box.checked && (name === 'street_section' || isLayerOn(name))

  /** Legt die Ebenen an, unter der Ebene `before`. */
  function add(before) {
    for (const [name, { color, from }] of Object.entries(LABELS)) {
      const id = idOf(name)
      const isStreet = name === 'street_section'
      map.addSource(id, { type: 'geojson', data: NOTHING, attribution })
      map.addLayer({
        id,
        type: 'symbol',
        source: id,
        minzoom: from,
        ...(FILTERS[name] && { filter: FILTERS[name] }),
        layout: {
          visibility: 'none',
          'text-field': ['get', 'text'],
          'text-font': ['Arial Bold'],
          // Ab Zoomstufe 18 sind auch die Hausnummern im Hintergrund größer.
          'text-size': isStreet ? ['step', ['zoom'], 13, 16, 15, 18, 18] : ['step', ['zoom'], 13, 18, 15],
          'text-padding': 4,
          // Neben dem Punkt der Einfahrt, wo Platz ist, sonst wäre er verdeckt.
          ...(name === 'parking_entrance' && {
            'text-variable-anchor': ['bottom', 'top', 'left', 'right'],
            'text-radial-offset': 0.7,
          }),
        },
        paint: { 'text-color': color, 'text-halo-color': COLORS.white, 'text-halo-width': isStreet ? 3 : 2.5 },
      }, before)
    }
    isReady = true
  }

  function legend() {
    const names = NAMES.filter(isShown)
    $('numbers-legend').hidden = !names.length
    $('numbers-rows').replaceChildren(...names.map((name) => {
      const { color, from, text } = LABELS[name]
      const mark = element('b', { textContent: '123', ariaHidden: 'true' })
      mark.style.color = color
      const zoom = element('small', { textContent: `ab ZL ${from}`, title: 'Zoomstufe, ab der die Zahlen erscheinen' })
      return element('li', {}, mark, element('span', { textContent: text }), zoom)
    }))
  }

  /** Lädt die Zahlen der sichtbaren Ebenen, soweit sie für den Ausschnitt noch fehlen. */
  async function refresh() {
    const [west, south, east, north] = map.getBounds().toArray().flat()
    const needed = NAMES.filter((name) => {
      if (!isShown(name) || map.getZoom() < LABELS[name].from) return false
      const has = loadedBoxes[name]
      return !has || west < has[0] || south < has[1] || east > has[2] || north > has[3]
    })
    running?.abort()
    if (!needed.length) return
    running = new AbortController()
    const { signal } = running
    const [dx, dy] = [(east - west) * MARGIN, (north - south) * MARGIN]
    const wide = [west - dx, south - dy, east + dx, north + dy]
    const results = await Promise.allSettled(needed.map(async (name) => {
      const features = await numbersIn(name, wide, signal)
      if (signal.aborted) return
      map.getSource(idOf(name)).setData({ type: 'FeatureCollection', features })
      loadedBoxes[name] = wide
    }))
    if (signal.aborted) return
    const failed = results.filter(({ status }) => status === 'rejected')
    for (const { reason } of failed) console.error(reason)
    $('numbers-note').textContent = failed.length ? 'Einige Zahlen lassen sich gerade nicht laden.' : ''
  }

  function show() {
    legend()
    if (!isReady) return
    for (const name of Object.keys(LABELS)) map.setLayoutProperty(idOf(name), 'visibility', isShown(name) ? 'visible' : 'none')
    // Eine Zahl je Garage: Ist sie selbst beschriftet, bleibt ihre Einfahrt ohne.
    map.setFilter(idOf('parking_entrance'), isLayerOn('parking_lot') ? ['!', ['get', 'is_drawn']] : null)
    refresh()
  }

  box.checked = new URLSearchParams(location.search).get('zahlen') === 'an'
  box.addEventListener('change', () => {
    changed()
    show()
    if (box.checked && map.getZoom() < STREETS_FROM) map.easeTo({ zoom: STREETS_FROM + 0.5 })
  })
  map.on('moveend', () => {
    clearTimeout(timer)
    timer = setTimeout(refresh, DELAY)
  })
  return { add, show, isChecked: () => box.checked }
}
