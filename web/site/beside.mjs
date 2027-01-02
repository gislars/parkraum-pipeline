// Fenster neben dem angeklickten Objekt, das Objekt selbst liegt auf einem Band
import COLORS from './colors.mjs'

// In Pixeln: Abstand des Fensters zum Objekt und zum Kartenrand, Abstand der Messpunkte, Raster der möglichen Plätze
const [BAND, MARGIN, STEP, GRID] = [20, 8, 8, 16]
const EDGE = 60 // So viele Pixel Karte bleiben um die Stelle neben einem festen Fenster frei.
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

/** Auf kleinen Bildschirmen steht das Fenster fest am Rand, siehe style.css. */
const isFixed = (popup) => getComputedStyle(popup.getElement()).position === 'fixed'

/** Verschiebt die Karte, bis die angeklickte Stelle neben dem festen Fenster zu sehen ist. */
function clear(map, popup) {
  const frame = map.getContainer().getBoundingClientRect()
  const panel = popup.getElement().getBoundingClientRect()
  const point = map.project(popup.getLngLat())
  // Am unteren Rand reicht es über die ganze Breite, sonst steht es links.
  const isBelow = panel.width >= innerWidth - 1
  const [left, right] = [Math.max(frame.left, isBelow ? 0 : panel.right), Math.min(frame.right, innerWidth)]
  const [top, bottom] = [Math.max(frame.top, 0), Math.min(frame.bottom, isBelow ? panel.top : innerHeight)]
  const shift = (value, from, to) => {
    const space = Math.min(EDGE, (to - from) / 2)
    return Math.min(0, value - from - space) || Math.max(0, value - to + space)
  }
  const by = [shift(frame.left + point.x, left, right), shift(frame.top + point.y, top, bottom)]
  if (right > left && bottom > top && by.some(Boolean)) map.panBy(by, { duration: 300 })
}

/** Scrollt im Fenster so weit, dass ein aufgeklappter Block zu sehen ist, sein Anfang bleibt unter der Überschrift. */
function reveal(block) {
  const content = block.closest('[role="dialog"]')
  const [frame, box] = [content, block].map((each) => each.getBoundingClientRect())
  const top = frame.top + (content.querySelector('h3')?.offsetHeight ?? 0)
  content.scrollTop += Math.max(0, Math.min(box.bottom - frame.bottom + MARGIN, box.top - top))
}

/** Verdeckt das feste Fenster, was gerade mit der Tastatur erreicht wurde, rückt die Seite nach oder das Fenster schließt. */
function uncover(map, popup, target) {
  if (!isFixed(popup) || target === map.getCanvas() || popup.getElement().contains(target)) return
  if (!target.matches(':focus-visible')) return
  const boxes = () => [popup.getElement(), target].map((each) => each.getBoundingClientRect())
  const isCovered = ([panel, box]) =>
    box.bottom > panel.top && box.top < panel.bottom && box.right > panel.left && box.left < panel.right
  const [panel, box] = boxes()
  if (!isCovered([panel, box])) return
  scrollBy({ top: box.bottom - panel.top + 2 * MARGIN, behavior: 'instant' })
  if (isCovered(boxes())) popup.remove()
}

/** Hält das Fenster neben dem Objekt, auch wenn sich Karte oder Bildschirm ändern. Liefert die Funktion für geänderten Inhalt. */
export function keepBeside(map, popup, geometries) {
  const arrange = () => (isFixed(popup) ? clear(map, popup) : placeBeside(map, popup, geometries))
  const moved = () => {
    if (isFixed(popup)) return
    const { clientWidth, clientHeight } = map.getContainer()
    const { x, y } = map.project(popup.getLngLat())
    // Ist die Stelle nicht mehr zu sehen, geht das Fenster mit ihr.
    if (x < 0 || y < 0 || x > clientWidth || y > clientHeight) return
    const frame = map.getContainer().getBoundingClientRect()
    const box = popup.getElement().getBoundingClientRect()
    const isCut = box.left < frame.left || box.top < frame.top || box.right > frame.right || box.bottom > frame.bottom
    const isOver = x > box.left - frame.left && x < box.right - frame.left && y > box.top - frame.top && y < box.bottom - frame.top
    if (isCut || isOver) arrange()
  }
  let clicked // `toggle` meldet auch Blöcke, die von Anfang an offen sind.
  popup.getElement().addEventListener('click', ({ target }) => (clicked = target.closest('summary')?.parentElement))
  // Beim Auf- und Zuklappen bleibt das Fenster stehen, sonst springt es unter dem Mauszeiger weg. `toggle` steigt nicht auf.
  popup.getElement().addEventListener('toggle', ({ target }) => {
    if (isFixed(popup)) clear(map, popup)
    else settle(map, popup)
    if (target.open && target === clicked) reveal(target)
  }, true)
  const focused = ({ target }) => requestAnimationFrame(() => popup.isOpen() && uncover(map, popup, target))
  document.addEventListener('focusin', focused)
  map.on('moveend', moved)
  map.on('resize', arrange)
  popup.on('close', () => {
    map.off('moveend', moved)
    map.off('resize', arrange)
    document.removeEventListener('focusin', focused)
  })
  arrange()
  return () => (isFixed(popup) ? clear(map, popup) : moved())
}

/** Verdeckt das Fenster die Stelle mangels Platz, rückt die Karte sie an den linken Rand. Danach passt es daneben. */
export function showSpot(map, popup) {
  if (isFixed(popup)) return
  const frame = map.getContainer().getBoundingClientRect()
  const box = popup.getElement().getBoundingClientRect()
  const { x, y } = map.project(popup.getLngLat())
  const isOver = x > box.left - frame.left && x < box.right - frame.left && y > box.top - frame.top && y < box.bottom - frame.top
  const free = frame.width - box.width - BAND - 2 * MARGIN
  if (isOver && free > BAND) map.panBy([x - Math.max(free - EDGE, free / 2), 0], { animate: false })
}

/** Größe des Fensters mit aufgeklapptem erstem Block: So viel Platz bekommt es von Anfang an. */
function sizeOf(popup) {
  const node = popup.getElement()
  const block = node.querySelector('details')
  const isOpen = block?.open
  node.style.removeProperty('--wide')
  if (block) block.open = true
  const { offsetWidth: width, offsetHeight: height } = node
  if (block) block.open = isOpen
  node.style.setProperty('--wide', `${width}px`)
  return { width, height }
}

const homes = new WeakMap() // Platz jedes Fensters neben seiner Stelle, in Pixeln

/** Stellt das Fenster an seinen Platz. Ragt es dort aus der Karte, rückt es nur so weit wie nötig. */
function settle(map, popup) {
  const point = map.project(popup.getLngLat())
  const { clientWidth, clientHeight } = map.getContainer()
  const { offsetWidth: width, offsetHeight: height } = popup.getElement()
  const within = (value, space) => Math.max(MARGIN, Math.min(value, space - MARGIN))
  const [x, y] = homes.get(popup)
  popup.setOffset([within(point.x + x, clientWidth - width) - point.x, within(point.y + y, clientHeight - height) - point.y])
}

/** Stellt das Fenster ganz auf die Karte, möglichst neben das Objekt und nah an die angeklickte Stelle. */
function placeBeside(map, popup, geometries) {
  const { clientWidth, clientHeight } = map.getContainer()
  popup.addClassName('beside')
  popup.getElement().style.setProperty('--room', `${clientHeight - 2 * MARGIN}px`)
  const { width, height } = sizeOf(popup)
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
  homes.set(popup, [best.x - point.x, best.y - point.y])
  settle(map, popup)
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
