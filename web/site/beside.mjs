// Fenster neben dem angeklickten Objekt, das Objekt selbst liegt auf einem Band
import COLORS from './colors.mjs'

// In Pixeln: Abstand des Fensters zum Objekt und zum Kartenrand, Abstand der Messpunkte, Raster der möglichen Plätze
const [BAND, MARGIN, STEP, GRID] = [20, 8, 8, 16]
const HIDDEN = 40 // So viele Pixel weiter weg darf das Fenster stehen, um einen Messpunkt mehr frei zu lassen.

/** Linien einer Geometrie, bei Flächen der Rand, bei Punkten Linien aus einem Punkt */
export const linesOf = ({ type, coordinates }) => ({
  Point: () => [[coordinates]],
  MultiPoint: () => coordinates.map((point) => [point]),
  LineString: () => [coordinates],
  MultiLineString: () => coordinates,
  Polygon: () => coordinates,
  MultiPolygon: () => coordinates.flat(),
})[type]()

/** Stellt das Fenster ganz auf die Karte, möglichst neben das Objekt und nah an die angeklickte Stelle. */
export function placeBeside(map, popup, geometries) {
  const { clientWidth, clientHeight } = map.getContainer()
  popup.addClassName('beside')
  const { offsetWidth: width, offsetHeight: height } = popup.getElement()
  const point = map.project(popup.getLngLat())
  const spots = geometries.flatMap(linesOf).flatMap((coordinates) => {
    const points = coordinates.map((each) => map.project(each))
    if (points.length === 1) return points
    return points.slice(1).flatMap((end, index) => {
      const start = points[index]
      const count = Math.max(1, Math.ceil(start.dist(end) / STEP))
      return Array.from({ length: count + 1 }, (_, step) => start.add(end.sub(start).mult(step / count)))
    })
  }).concat(point).filter(({ x, y }) => x >= 0 && y >= 0 && x <= clientWidth && y <= clientHeight)

  const steps = (space) => Array.from({ length: Math.max(0, Math.floor((space - 2 * MARGIN) / GRID)) + 1 },
    (_, index) => MARGIN + index * GRID)
  let best = { cost: Infinity }
  for (const x of steps(clientWidth - width)) {
    for (const y of steps(clientHeight - height)) {
      const hidden = spots.filter((spot) => spot.x > x - BAND && spot.x < x + width + BAND
        && spot.y > y - BAND && spot.y < y + height + BAND).length
      const away = Math.hypot(Math.max(x - point.x, 0, point.x - x - width), Math.max(y - point.y, 0, point.y - y - height))
      // Bei gleichem Abstand lieber mittig neben der Stelle
      const middle = Math.hypot(x + width / 2 - point.x, y + height / 2 - point.y)
      const cost = hidden * HIDDEN + away + middle / 10
      if (cost < best.cost) best = { cost, x, y }
    }
  }
  popup.options.anchor = 'top-left'
  popup.setOffset([best.x - point.x, best.y - point.y])
}

const MARKS = ['marked_edge', 'marked']

/**
 * Markiert ein Objekt wie die gewählte Straße: Linien und Flächen mit einem Band darunter, Punkte mit einem Ring.
 * `from` nennt Quelle und Filter, `width` die Breite einer Linie, `before` die Ebene über dem Band.
 */
export function markObject(map, from, isPoint, width, before) {
  unmarkObject(map)
  const ring = (radius, stroke) => ({ 'circle-radius': radius, 'circle-opacity': 0, 'circle-stroke-width': stroke })
  const looks = isPoint
    ? [{ ...ring(11, 7), 'circle-stroke-color': COLORS.text }, { ...ring(12, 5), 'circle-stroke-color': COLORS.street }]
    : [
        { 'line-color': COLORS.text, 'line-width': width(3.9) },
        { 'line-color': COLORS.street, 'line-width': width(3.2) },
      ]
  for (const [index, id] of MARKS.entries()) {
    map.addLayer({
      id,
      type: isPoint ? 'circle' : 'line',
      ...from,
      ...(isPoint ? {} : { layout: { 'line-cap': 'round', 'line-join': 'round' } }),
      paint: looks[index],
    }, before)
  }
}

export function unmarkObject(map) {
  for (const id of MARKS) if (map.getLayer(id)) map.removeLayer(id)
}
