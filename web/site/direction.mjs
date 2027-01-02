// Zeichenrichtung eines Ways in OSM: seine Linie mit Pfeilen, solange etwas an ihm ausgewählt ist
import COLORS from './colors.mjs'
import { getJson, items } from './common.mjs'
import { linesOf } from './beside.mjs'

const SOURCE = 'direction'
const ARROW = 'direction_arrow'
const METRES = 111_320 // je Breitengrad
const NOTHING = { type: 'FeatureCollection', features: [] }

/**
 * Linie des Ways, zurückgerechnet aus einem Bordstein: Der liegt überall `metres` daneben, positiv links.
 * An Knicken zählt die Mitte beider Richtungen, das genügt zum Zeichnen.
 */
export function wayLine(line, metres) {
  const flat = Math.cos((line[0][1] * Math.PI) / 180) // Ein Grad Länge ist kürzer als ein Grad Breite.
  const points = line.map(([x, y]) => [x * flat * METRES, y * METRES])
  const directions = points.slice(1).map(([x, y], index) => {
    const [dx, dy] = [x - points[index][0], y - points[index][1]]
    const length = Math.hypot(dx, dy) || 1
    return [dx / length, dy / length]
  })
  return points.map(([x, y], index) => {
    const before = directions[index - 1] ?? directions[index]
    const after = directions[index] ?? before
    const [dx, dy] = [before[0] + after[0], before[1] + after[1]]
    const length = Math.hypot(dx, dy) || 1
    return [(x + (dy / length) * metres) / (flat * METRES), (y - (dx / length) * metres) / METRES]
  })
}

/** Dunkler Pfeil mit hellem Rand, erkennbar auf Karte und Luftbild */
function arrow() {
  const size = 32
  const context = Object.assign(document.createElement('canvas'), { width: size, height: size }).getContext('2d')
  Object.assign(context, { lineCap: 'round', lineJoin: 'round' })
  for (const [color, width] of [[COLORS.white, 10], [COLORS.text, 4.5]]) {
    Object.assign(context, { strokeStyle: color, lineWidth: width })
    context.beginPath()
    context.moveTo(11, 7)
    context.lineTo(21, 16)
    context.lineTo(11, 25)
    context.stroke()
  }
  return context.getImageData(0, 0, size, size)
}

/** Ergänzt die noch leeren Ebenen unter der Ebene `before`. */
export function addDirection(map, before) {
  map.addImage(ARROW, arrow(), { pixelRatio: 2 })
  map.addSource(SOURCE, { type: 'geojson', data: NOTHING })
  const line = (id, color, width) =>
    map.addLayer({ id, type: 'line', source: SOURCE, paint: { 'line-color': color, 'line-width': width, 'line-opacity': 0.8 } }, before)
  line('direction_edge', COLORS.white, 3)
  line('direction', COLORS.text, 1)
  map.addLayer({
    id: ARROW,
    type: 'symbol',
    source: SOURCE,
    layout: {
      'symbol-placement': 'line',
      'symbol-spacing': 80,
      'icon-image': ARROW,
      'icon-allow-overlap': true,
      'icon-ignore-placement': true,
    },
  }, before)
}

function pointDistance([x, y], [toX, toY]) {
  return Math.hypot((toX - x) * Math.cos((y * Math.PI) / 180), toY - y)
}

let current // zuletzt verlangter Way, ältere Antworten verfallen
/** Zeigt die Zeichenrichtung eines Ways, bis sich `popup` schließt. Flächen haben keinen Bordstein und bleiben ohne. */
export async function showDirection(map, way, popup) {
  const own = (current = {})
  popup.on('close', () => {
    if (current !== own) return
    current = undefined
    map.getSource(SOURCE).setData(NOTHING)
  })
  const { features } = await getJson(`${items('kerb_line')}?way_id=${way}`)
  // In engen Kurven endet der innere Bordstein zu früh, der äußere ist länger und folgt dem Way ganz.
  const length = ({ geometry }) => linesOf(geometry).flatMap((line) => line.slice(1).map((point, index) => pointDistance(line[index], point))).reduce((sum, each) => sum + each, 0)
  const [kerb] = (features ?? []).sort((a, b) => length(b) - length(a))
  if (!kerb || current !== own) return
  const coordinates = linesOf(kerb.geometry).map((line) => wayLine(line, kerb.properties.offset_m))
  map.getSource(SOURCE).setData({ type: 'MultiLineString', coordinates })
}
