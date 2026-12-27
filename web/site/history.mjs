// Verlauf der Erfassung einer Region als Flächendiagramm
import COLORS from './colors.mjs'
import { $, element, getJson } from './common.mjs'

const NEW = COLORS.accent
const OLD = COLORS.old_tags
const NONE = COLORS.track
const YEAR = 365 * 24 * 3600 * 1000
const [HEIGHT, LEFT, RIGHT, TOP, BOTTOM] = [320, 44, 12, 10, 290]

const decimal = (value) => value.toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const percent = (value) => `${decimal(value)} %`
const date = (day) => new Date(day).toLocaleDateString('de-DE', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })

/** Gemessene Tage eines Gebiets, neue Gebiete haben noch keine älteren. */
const measured = ({ days }, area) =>
  days
    .map((day, index) => ({ day, time: Date.parse(day), old: area.old[index], new: area.new[index] }))
    .filter((point) => point.new !== null)
    .map((point) => ({ ...point, all: Math.min(100, point.old + point.new) }))

function legend(label, color) {
  const mark = element('i', color ? {} : { className: 'dash' })
  if (color) mark.style.background = color
  return element('li', {}, mark, label)
}

/** Zeigt den Abschnitt, sobald Werte für mindestens ein Jahr vorliegen. */
export async function showHistory(region, levels) {
  const data = await getJson(`export/${region.name}/history.json`)
  const areas = data.areas.map((area) => ({ ...area, points: measured(data, area) })).filter(({ points }) => points.length > 1)
  const whole = areas.find(({ admin_level: level }) => level === null)
  if (!whole || whole.points.at(-1).time - whole.points[0].time < YEAR) return
  $('history').hidden = false
  const [start, end] = [whole.points[0], whole.points.at(-1)]
  if (!data.begin) {
    $('history-text').textContent = `Seit ${date(start.day)} hat sich die Erfassung kaum verändert: Damals waren ${percent(start.all)} der Straßenseiten erfasst, heute sind es ${percent(end.all)}.`
    return
  }

  $('history-area').add(new Option(region.label, whole.id))
  for (const [level, group] of Object.entries(Object.groupBy(areas.filter((area) => area !== whole), (area) => area.admin_level))) {
    if (group.length < 2) continue
    const options = group.toSorted((a, b) => a.name.localeCompare(b.name, 'de')).map(({ name, id }) => new Option(name, id))
    $('history-area').append(element('optgroup', { label: levels[level] ?? `Ebene ${level}` }, ...options))
  }
  const first = new Date(start.time).getUTCFullYear()
  $('history-full-label').hidden = data.begin <= start.day
  $('history-full-label').append(` ab ${first} zeigen`)
  $('history-figure').hidden = false

  const chart = $('history-chart')
  const tip = $('history-tip')
  const svg = chart.querySelector('svg')
  let area, points, cursor, x, width
  let at = 0

  function draw(name, attributes, text) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', name)
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value)
    if (text) node.textContent = text
    svg.append(node)
    return node
  }

  function hide() {
    tip.hidden = true
    cursor.setAttribute('visibility', 'hidden')
  }

  function show(index) {
    at = Math.max(0, Math.min(points.length - 1, index))
    const point = points[at]
    const position = x(point.time)
    cursor.setAttribute('x1', position)
    cursor.setAttribute('x2', position)
    cursor.setAttribute('visibility', 'visible')
    const lines = [`erfasst: ${percent(point.all)}`, `heutiges Schema: ${percent(point.new)}`, `altes Schema: ${percent(point.old)}`]
    const other = area !== whole && whole.points.find(({ day }) => day === point.day)
    if (other) lines.push(`${region.label} insgesamt: ${percent(other.all)}`)
    tip.replaceChildren(element('b', { textContent: date(point.day) }), ...lines.map((textContent) => element('span', { textContent })))
    tip.hidden = false
    const beside = position + 12 + tip.offsetWidth > width ? position - 12 - tip.offsetWidth : position + 12
    tip.style.left = `${Math.max(0, beside)}px`
  }

  function render() {
    width = chart.clientWidth
    const from = $('history-full').checked ? start.day : data.begin
    area = areas.find(({ id }) => id === $('history-area').value)
    points = area.points.filter(({ day }) => day >= from)
    at = points.length - 1
    const right = width - RIGHT
    const begin = Date.parse(from)
    x = (time) => LEFT + ((time - begin) / (end.time - begin)) * (right - LEFT)
    const y = (value) => BOTTOM - (value / 100) * (BOTTOM - TOP)
    const line = (list, value) => list.map((point) => `${x(point.time).toFixed(1)},${y(value(point)).toFixed(1)}`)
    const shape = (upper, lower, fill) => draw('polygon', { points: [...line(points, upper), ...line(points, lower).reverse()].join(' '), fill })

    svg.replaceChildren()
    svg.setAttribute('height', HEIGHT)
    draw('rect', { x: LEFT, y: TOP, width: right - LEFT, height: BOTTOM - TOP, fill: NONE })
    shape((point) => point.new, () => 0, NEW)
    shape((point) => point.all, (point) => point.new, OLD)
    const both = points.filter((point) => point.new > 0 && point.old > 0)
    if (both.length) draw('polyline', { points: line(both, (point) => point.new).join(' '), fill: 'none', stroke: COLORS.white, 'stroke-width': 2 })
    for (const value of [0, 25, 50, 75, 100]) {
      draw('line', { x1: LEFT, x2: right, y1: y(value), y2: y(value), stroke: value ? 'rgb(28 37 48 / .12)' : COLORS.axis })
      draw('text', { x: LEFT - 8, y: y(value) + 4, 'text-anchor': 'end' }, `${value} %`)
    }
    for (let year = first; year <= new Date(end.time).getUTCFullYear(); year++) {
      const position = x(Date.UTC(year, 0, 1))
      if (position < LEFT) continue
      // Am rechten Rand ragte die Jahreszahl hinaus.
      if (position < right - 16) draw('text', { x: position, y: BOTTOM + 20, 'text-anchor': position - LEFT < 16 ? 'start' : 'middle' }, `${year}`)
    }
    const entries = [legend('heutiges Schema', NEW), legend('altes Schema (parking:lane)', OLD), legend('nicht erfasst', NONE)]
    if (area !== whole) {
      const compared = whole.points.filter(({ day }) => day >= from)
      draw('polyline', { points: line(compared, (point) => point.all).join(' '), fill: 'none', stroke: COLORS.text, 'stroke-width': 2, 'stroke-dasharray': '6 4' })
      entries.push(legend(`${region.label} insgesamt`))
    }
    cursor = draw('line', { y1: TOP, y2: BOTTOM, stroke: COLORS.text, visibility: 'hidden' })
    tip.hidden = true

    const [before, now] = [points[0], points.at(-1)]
    const name = area === whole ? region.label : area.name
    $('history-text').textContent =
      `Am ${date(before.day)} waren in ${name} ${percent(before.all)} der Straßenseiten erfasst, am ${date(now.day)} ${percent(now.all)}.` +
      (now.old >= 0.1 ? ` Davon entfallen ${decimal(now.old)} Prozentpunkte auf das alte Schema. Diese Angaben fehlen in allen anderen Zahlen auf dieser Seite.` : '')
    $('history-legend').replaceChildren(...entries)
    $('history-rows').replaceChildren(
      ...points.toReversed().map((point) =>
        element(
          'tr',
          {},
          element('td', { textContent: date(point.day) }),
          ...[point.all, point.new, point.old].map((value) => element('td', { className: 'number', textContent: percent(value) })),
        ),
      ),
    )
  }

  const nearest = (event) => {
    const position = event.clientX - svg.getBoundingClientRect().left
    const distance = (point) => Math.abs(x(point.time) - position)
    return points.reduce((best, point, index) => (distance(point) < distance(points[best]) ? index : best), 0)
  }
  svg.addEventListener('pointermove', (event) => show(nearest(event)))
  svg.addEventListener('pointerdown', (event) => show(nearest(event)))
  svg.addEventListener('pointerleave', (event) => event.pointerType === 'mouse' && hide())
  chart.addEventListener('focus', () => show(at))
  chart.addEventListener('blur', hide)
  chart.addEventListener('keydown', (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
    if (!step) return
    event.preventDefault()
    show(at + step)
  })
  $('history-area').addEventListener('change', render)
  $('history-full').addEventListener('change', render)
  addEventListener('resize', render)
  render()
}
