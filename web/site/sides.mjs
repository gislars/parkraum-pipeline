// Straßenseiten als Himmelsrichtung: „rechts“ gilt in Zeichenrichtung von OSM, die auf der Karte niemand sieht.
import { base, getJson } from './common.mjs'

const NAMES = {
  N: 'Nordseite', NE: 'Nordostseite', E: 'Ostseite', SE: 'Südostseite',
  S: 'Südseite', SW: 'Südwestseite', W: 'Westseite', NW: 'Nordwestseite',
}
export const sideName = (side) => (side.is_median ? 'Mittelstreifen' : NAMES[side.compass] ?? 'Straßenseite')

/** Seite eines Parkstreifens aus dem Straßennetz, damit sie so heißt wie im Fenster der Straße. Fehlt sie dort, leer. */
export async function networkSide(segment) {
  const [side] = await getJson(`${base}api/functions/api.segment_side/items.json?${new URLSearchParams({ segment })}`)
  return side?.compass || side?.is_median ? sideName(side) : undefined
}

/**
 * Seite aus der Richtung der Linie, für Straßenseiten außerhalb des Netzes. Läuft sie an der Stelle `near` um mehr als
 * eine Achteldrehung anders, etwa in einer Schleife, zählt die Richtung dort, wie in core.strip_compass().
 */
export function lineSide({ type, coordinates }, side, near) {
  if (!type.endsWith('LineString')) return undefined
  const lines = type === 'LineString' ? [coordinates] : coordinates
  const line = lines.reduce((longest, each) => (each.length > longest.length ? each : longest))
  const flat = Math.cos((line[0][1] * Math.PI) / 180) // Ein Grad Länge ist kürzer als ein Grad Breite.
  const points = line.map(([x, y]) => [(x - near.lng) * flat, y - near.lat])
  const azimuth = ([x1, y1], [x2, y2]) => (x1 === x2 && y1 === y2 ? undefined : Math.atan2(x2 - x1, y2 - y1))
  const distance = ([x1, y1], [x2, y2]) => {
    const [dx, dy] = [x2 - x1, y2 - y1]
    const part = Math.max(0, Math.min(1, -(x1 * dx + y1 * dy) / (dx * dx + dy * dy || 1)))
    return Math.hypot(x1 + part * dx, y1 + part * dy)
  }
  const pieces = points.slice(1).map((end, index) => [points[index], end])
  const here = azimuth(...pieces.reduce((best, each) => (distance(...each) < distance(...best) ? each : best)))
  const whole = azimuth(points[0], points.at(-1))
  const chosen = whole === undefined || Math.cos(here - whole) < Math.SQRT1_2 ? here : whole
  if (chosen === undefined) return undefined
  return Object.values(NAMES)[(Math.round(chosen / (Math.PI / 4) + (side === 'right' ? 2 : 6)) + 8) % 8]
}
