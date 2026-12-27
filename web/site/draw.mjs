// Fläche auf der Karte zeichnen. Punkte sind [Länge, Breite], die Fläche schließt sich von selbst.

const MAX_POINTS = 100 // sonst wird die Adresse für die API zu lang
const NEAR = 10 // Pixel

const turn = (a, b, c) => Math.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
const cross = (a, b, c, d) => turn(a, b, c) !== turn(a, b, d) && turn(c, d, a) !== turn(c, d, b)

/** Ob sich die Ränder der geschlossenen Fläche kreuzen. Dann wäre unklar, was innen liegt. */
export function isTangled(points) {
  const edges = points.map((point, index) => [point, points[(index + 1) % points.length]])
  return edges.some((edge, i) =>
    edges.some((other, j) => j > i + 1 && !(i === 0 && j === edges.length - 1) && cross(...edge, ...other)),
  )
}

/** Fläche in m², genau genug für Städte. */
export function squareMetres(points) {
  const scale = 111320
  const narrow = Math.cos((points[0][1] * Math.PI) / 180)
  const [x0, y0] = points[0]
  const local = points.map(([x, y]) => [(x - x0) * scale * narrow, (y - y0) * scale])
  const doubled = local.reduce((sum, [x, y], index) => {
    const [nextX, nextY] = local[(index + 1) % local.length]
    return sum + x * nextY - nextX * y
  }, 0)
  return Math.abs(doubled) / 2
}

const closed = (points) => [...points, points[0]].map((point) => point.join(' ')).join(',')
export const polygonText = (points) => `POLYGON((${closed(points)}))`
export const borderText = (points) => `LINESTRING(${closed(points)})`

export const toAddress = (points) => points.map((point) => point.join(',')).join(';')
export function fromAddress(text) {
  const points = (text ?? '').split(';').map((pair) => pair.split(',').map(Number))
  const valid = points.every(([x, y, ...rest]) => !rest.length && Math.abs(x) <= 180 && Math.abs(y) <= 90)
  return valid && points.length >= 3 && points.length <= MAX_POINTS && !isTangled(points) ? points : null
}

/** Mitte jeder Kante, die Mitte mit der Nummer n liegt hinter Eckpunkt n. */
const middles = (points) =>
  points.map(([x, y], index) => {
    const [nextX, nextY] = points[(index + 1) % points.length]
    return [(x + nextX) / 2, (y + nextY) / 2]
  })

/** Zeichnung für die Karte, zum Bearbeiten auch mit den Mitten der Kanten. */
export const shape = (points, editable = false) => {
  const feature = (type, coordinates, middle = false) => ({
    type: 'Feature',
    properties: { middle },
    geometry: { type, coordinates },
  })
  const ring = [...points, points[0]]
  return {
    type: 'FeatureCollection',
    features: [
      ...(points.length > 2 ? [feature('Polygon', [ring])] : []),
      ...(points.length > 1 ? [feature('LineString', ring)] : []),
      ...(editable ? middles(points) : []).map((point) => feature('Point', point, true)),
      ...points.map((point) => feature('Point', point)),
    ],
  }
}

/**
 * Meldet `show(points, editable)` bei jeder Änderung, `finished(points)` am Ende und nach jedem Bearbeiten,
 * `corner(point, move, remove)` beim Klick auf einen Eckpunkt und `hint(text)` mit dem nächsten Schritt.
 * `click` gibt zurück, ob der Klick zum Zeichnen gehörte, `aim` sagt vorher, was Enter an dieser Stelle täte.
 */
export function drawing(map, { show, finished, corner, hint }) {
  let points = null // beim Zeichnen
  let done = null // fertige Fläche, die sich bearbeiten lässt
  let drag = null // { points, index } beim Verschieben eines Eckpunkts
  let moving = null // { points, index }, wenn der nächste Klick den Eckpunkt setzt: verschieben ohne zu ziehen
  let ended = 0

  const isNear = (event, point, reach = NEAR) => {
    const { x, y } = map.project(point)
    return Math.hypot(event.point.x - x, event.point.y - y) <= reach
  }
  const rounded = ({ lngLat }) => [lngLat.lng, lngLat.lat].map((value) => Number(value.toFixed(6)))

  // ---- Bearbeiten

  function edit(ready) {
    done = ready
    moving = null
    map.getContainer().classList.remove('drawing')
    show(done, true)
    hint('Punkte ziehen oder anklicken, um die Fläche zu ändern. Die kleinen Punkte fügen Ecken hinzu.')
  }
  function move(movedPoints, index) {
    moving = { points: movedPoints, index }
    map.getContainer().classList.remove('handle')
    map.getContainer().classList.add('drawing')
    show(movedPoints, true)
    hint('Wähle die neue Stelle in der Karte. Escape bricht ab.')
  }
  /** Übernimmt die Änderung oder kehrt zur bisherigen Fläche zurück. */
  function accept(changedPoints) {
    if (isTangled(changedPoints)) {
      show(done, true)
      hint('Nicht übernommen: Die Ränder würden sich kreuzen.')
    } else finished(changedPoints)
  }
  function grab(event, reach) {
    if (!done || drag || moving) return
    const index = done.findIndex((point) => isNear(event, point, reach))
    if (index >= 0) drag = { points: done, index, moved: false }
    else {
      const after = middles(done).findIndex((point) => isNear(event, point, reach))
      if (after < 0 || done.length >= MAX_POINTS) return
      drag = { points: done.toSpliced(after + 1, 0, middles(done)[after]), index: after + 1, moved: false }
    }
    // Sonst verschiebt sich die Karte.
    event.preventDefault()
  }
  function pull(event) {
    if (!drag) return
    drag.points = drag.points.with(drag.index, rounded(event))
    drag.moved = true
    show(drag.points, true)
  }
  function drop() {
    if (!drag) return
    const { points: changedPoints, moved } = drag
    drag = null
    if (moved) accept(changedPoints)
  }
  function cancelDrag() {
    drag = null
    if (done) show(done, true)
  }

  map.on('mousedown', (event) => {
    if (event.originalEvent.button === 0) grab(event, NEAR)
  })
  map.on('mousemove', (event) => {
    if (drag) pull(event)
    else if (done && !moving) {
      const isHandle = [...done, ...middles(done)].some((point) => isNear(event, point))
      map.getContainer().classList.toggle('handle', isHandle)
    }
  })
  // Auch, wenn die Maus außerhalb der Karte losgelassen wird
  addEventListener('mouseup', drop)
  map.on('touchstart', (event) => {
    if (event.points.length > 1) cancelDrag()
    else grab(event, 2 * NEAR)
  })
  map.on('touchmove', pull)
  map.on('touchend', drop)
  map.on('touchcancel', cancelDrag)

  // ---- Zeichnen

  function changed() {
    show(points)
    if (points.length < 3) hint('Klicke die Eckpunkte der Fläche nacheinander in die Karte.')
    else if (isTangled(points)) hint('Die Ränder kreuzen sich. Setze weitere Punkte oder entferne den letzten.')
    else hint('Zum Abschließen doppelklicken, den ersten Punkt anklicken oder „Fertig“ wählen.')
  }
  function stop() {
    points = done = drag = moving = null
    map.getContainer().classList.remove('drawing', 'handle')
  }
  function finish() {
    if (!points || points.length < 3 || isTangled(points)) return
    const result = points
    ended = performance.now()
    stop()
    finished(result)
  }
  function undo() {
    if (!points?.length) return
    points = points.slice(0, -1)
    changed()
  }

  /** Zeigt, wie die Fläche mit einem Punkt an dieser Stelle aussähe. */
  function hover(event) {
    if (points?.length) show([...points, rounded(event)])
    else if (moving) show(moving.points.with(moving.index, rounded(event)), true)
  }
  map.on('mousemove', hover)
  map.on('dblclick', (event) => {
    if (points || performance.now() - ended < 500) event.preventDefault()
    finish()
  })
  addEventListener('keydown', (event) => {
    if (!points || event.target.closest?.('button, input, select, a')) return
    if (event.key === 'Enter') finish()
    else if (event.key === 'Backspace') undo()
    else return
    event.preventDefault()
  })

  return {
    get active() {
      return points !== null
    },
    start() {
      stop()
      points = []
      map.getContainer().classList.add('drawing')
      changed()
    },
    click(event) {
      // Der zweite Klick eines Doppelklicks trifft die gerade fertige Fläche.
      if (performance.now() - ended < 500) return true
      if (moving) {
        const changedPoints = moving.points.with(moving.index, rounded(event))
        edit(done)
        accept(changedPoints)
        return true
      }
      if (done) {
        const index = done.findIndex((point) => isNear(event, point))
        const after = index < 0 ? middles(done).findIndex((point) => isNear(event, point)) : -1
        if (index >= 0) corner(done[index], () => move(done, index), done.length > 3 ? () => accept(done.toSpliced(index, 1)) : null)
        else if (after >= 0 && done.length < MAX_POINTS) move(done.toSpliced(after + 1, 0, middles(done)[after]), after + 1)
        else return false
        return true
      }
      if (!points) return false
      if (points.length > 2 && isNear(event, points[0])) finish()
      // Mit der Maus folgt noch ein Doppelklick, zweimal Enter schließt gleich ab.
      else if (points.length && isNear(event, points.at(-1))) {
        if (event.byKeyboard) finish()
      }
      else if (points.length >= MAX_POINTS) hint(`Mehr als ${MAX_POINTS} Punkte sind nicht möglich.`)
      else {
        points = [...points, rounded(event)]
        changed()
      }
      return true
    },
    aim(event) {
      if (moving) return 'Enter setzt den Eckpunkt hierhin, Escape bricht ab.'
      if (points) {
        const isEnd = points.length > 2 && [points[0], points.at(-1)].some((point) => isNear(event, point))
        if (isEnd) return 'Enter schließt die Fläche ab.'
        return `Enter setzt Eckpunkt ${points.length + 1}.${points.length ? ' Die Rücktaste entfernt den letzten.' : ''} Escape bricht ab.`
      }
      if (done?.some((point) => isNear(event, point))) return 'Eckpunkt. Enter verschiebt oder entfernt ihn.'
      if (done && middles(done).some((point) => isNear(event, point))) return 'Mitte einer Kante. Enter fügt einen Eckpunkt hinzu.'
      return null
    },
    /** Bricht das Verschieben eines Eckpunkts ab und sagt, ob es etwas abzubrechen gab. */
    release() {
      if (!moving) return false
      edit(done)
      return true
    },
    edit,
    hover,
    finish,
    undo,
    stop,
  }
}
