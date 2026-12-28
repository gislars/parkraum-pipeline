// Ansicht „Stellplätze je Straße“: Stellplätze je 100 m von Kreuzung zu Kreuzung (ADR 0037)
import SETTINGS from './density.mjs'
import { linesOf, placeBeside } from './beside.mjs'
import COLORS from './colors.mjs'
import { $, LIMITS, MANAGEMENT, base, element, getJson, items, number } from './common.mjs'
import { links, osmLink } from './links.mjs'

const SOURCE = 'street_section'
const NO_NAME = 'Straße ohne Namen'
const CLASSES = SETTINGS.classes.map(({ below, color, width }, index) => {
  const from = SETTINGS.classes[index - 1]?.below
  const text = !below ? `ab ${from}` : from ? `${from} bis unter ${below}` : `unter ${below}`
  return { below, text, color: COLORS.scale[color], width }
})

// ---- Linien

const kindOf = ({ coverage_percent: percent, capacity }) =>
  (percent ?? 100) < SETTINGS.min_coverage ? 'unknown' : capacity ? 'some' : 'none'
const isKnown = ['>=', ['coalesce', ['get', 'coverage_percent'], 100], SETTINGS.min_coverage]
const hasSpaces = ['>', ['get', 'capacity'], 0]
const KINDS = {
  some: ['all', isKnown, hasSpaces],
  none: ['all', isKnown, ['!', hasSpaces]],
  unknown: ['!', isKnown],
}
const byZoom = (width) => ['interpolate', ['linear'], ['zoom'], ...SETTINGS.zoom.flatMap((step) => [step.level, width(step)])]
const zoomed = (width) => byZoom((step) => ['*', step.width, width])
const byClass = (key) => ['step', ['get', 'capacity_per_100_m'], CLASSES[0][key],
  ...CLASSES.slice(1).flatMap((each, index) => [CLASSES[index].below, each[key]])]
const wider = (extra) => ['+', ['case', KINDS.some, byClass('width'), 3], extra]
// Sehr schmale Linien verschwinden, darunter geht es deshalb nicht.
const [MIN_WIDTH, MIN_DASHES] = [1.2, 1.5]
const filled = (rim) => byZoom((step) => ['+', step.width * rim, ['max', MIN_WIDTH,
  ['*', step.width, ['case', ['==', ['get', 'is_dual_carriageway'], true], step.two_lines, 1], byClass('width')]]])
const dashed = byZoom((step) => Math.max(MIN_DASHES, 2 * step.width))
const only = (id = '') => ['==', ['get', 'id'], id]
const line = (id, paint, filter, layout = {}) => ({
  id: `street_${id}`,
  type: 'line',
  source: SOURCE,
  'source-layer': `api.${SOURCE}`,
  filter,
  layout: { ...layout, visibility: 'none' },
  paint,
})
// Der ausgewählte Abschnitt liegt auf einem Band in der Farbe der gesuchten Straße, mit dunklem Rand. Ohne Striche,
// die stehen für „keine Stellplätze“.
const CHOSEN = ['street_chosen_edge', 'street_chosen']
const ROUND = { 'line-cap': 'round', 'line-join': 'round' }
const LINES = [
  line('chosen_edge', { 'line-color': COLORS.text, 'line-width': zoomed(wider(19)) }, only(), ROUND),
  line('chosen', { 'line-color': COLORS.street, 'line-width': zoomed(wider(14)) }, only(), ROUND),
  line('some_edge', { 'line-color': COLORS.dark, 'line-width': filled(2.5) }, KINDS.some),
  line('some', { 'line-color': byClass('color'), 'line-width': filled(0) }, KINDS.some),
  // Heller Grund für die Striche, nur auf dem Luftbild sichtbar, siehe onDark()
  line('none_edge', { 'line-color': COLORS.white, 'line-width': 3.5, 'line-opacity': 0 }, KINDS.none),
  line('none', { 'line-color': COLORS.dark, 'line-width': dashed, 'line-dasharray': [4, 2.5] }, KINDS.none),
  line('unknown', { 'line-color': COLORS.not_recorded, 'line-width': zoomed(5), 'line-dasharray': [0.8, 0.8] }, KINDS.unknown),
]
const CLICKABLE = Object.keys(KINDS).map((kind) => `street_${kind}`)

// ---- Legende

function legendRow(text, color, height, dashes) {
  const mark = element('i')
  mark.style.height = `max(${dashes ? MIN_DASHES : MIN_WIDTH}px, ${height}px * var(--zoom-width, 1))`
  mark.style.background = dashes
    ? `repeating-linear-gradient(90deg, ${color} 0 ${dashes}px, transparent ${dashes}px ${dashes * 1.7}px)` : color
  if (!dashes) mark.style.outline = `calc(1.25px * var(--zoom-width, 1)) solid ${COLORS.dark}`
  return element('li', {}, mark, element('span', { textContent: text }))
}
const legend = () => [
  ...CLASSES.map(({ text, color, width }) => legendRow(text, color, width)),
  legendRow('keine Stellplätze', COLORS.dark, 2, 9),
  legendRow('Parken überwiegend nicht erfasst', COLORS.not_recorded, 5, 5),
  element('li', { className: 'note', textContent: 'Zwei Linien: getrennte Fahrbahnen mit gemeinsamem Wert.' }),
]

/** Die Linien der Legende sind so breit wie gerade auf der Karte. */
function scaleLegend(map) {
  const zoom = map.getZoom()
  const next = SETTINGS.zoom.findIndex(({ level }) => level > zoom)
  const [from, to] = [SETTINGS.zoom.at(next < 0 ? -1 : Math.max(next - 1, 0)), SETTINGS.zoom.at(next)]
  const part = next > 0 ? (zoom - from.level) / (to.level - from.level) : 0
  $('street-legend').style.setProperty('--zoom-width', from.width + part * (to.width - from.width))
}

// ---- Fenster

const SIDES = {
  N: 'Nordseite', NE: 'Nordostseite', E: 'Ostseite', SE: 'Südostseite',
  S: 'Südseite', SW: 'Südwestseite', W: 'Westseite', NW: 'Nordwestseite',
}
const sideName = (side) => (side.is_median ? 'Mittelstreifen' : SIDES[side.compass] ?? 'Straßenseite')
const places = (count) => `${number(count)} ${count === 1 ? 'Stellplatz' : 'Stellplätze'}`

/** „Karl-Marx-Straße, Uthmannstraße bis Kienitzer Straße“, von West nach Ost oder von Nord nach Süd gelesen */
function titleOf(section) {
  const dx = (section.to_lon - section.from_lon) * Math.cos((section.from_lat * Math.PI) / 180)
  const dy = section.to_lat - section.from_lat
  const isForward = Math.abs(dx) >= Math.abs(dy) ? dx >= 0 : dy <= 0
  const ends = [section.from_street, section.to_street]
  const [from, to] = isForward ? ends : ends.reverse()
  const reach = from && from === to ? `bei ${from}`
    : from && to ? `${from} bis ${to}`
      : from || to ? `an ${from ?? to}` : 'ohne Querstraße'
  return `${section.name ?? NO_NAME}, ${reach}`
}

const DAYS = {
  Mo: 'Mo', Tu: 'Di', We: 'Mi', Th: 'Do', Fr: 'Fr', Sa: 'Sa', Su: 'So', PH: 'Feiertag', SH: 'Schulferien', off: 'nicht',
}
const limitName = (value) => LIMITS[value.replace(/_only$/, '')] ?? value
/** „no_stopping @ (Mo-Fr 07:00-18:00)“ wird zu „absolutes Halteverbot Mo-Fr 07:00-18:00“. */
function timesOf({ restriction_conditional: conditional, restrictions_temporary: temporary, maxstay }) {
  const found = [...(conditional ?? '').matchAll(/([a-z_]+)\s*@\s*\(([^)]*)\)/g)].map(([, value, times]) =>
    `${limitName(value)} ${times.replace(/\b(Mo|Tu|We|Th|Fr|Sa|Su|PH|SH|off)\b/g, (day) => DAYS[day]).replace(/,(?=\d)/g, ' und ')}`)
  // Zeiten stehen nicht immer im selben Tag, dann bleibt es bei der Art.
  const missing = temporary.map(limitName).filter((name) => !found.some((text) => text.startsWith(name)))
  return [...found, ...missing.map((name) => (name === LIMITS.time_limited && maxstay ? `${name} ${maxstay}` : name))].join('; ')
}
const sumBy = (rows, key) => {
  const sums = new Map()
  for (const row of rows) sums.set(key(row), (sums.get(key(row)) ?? 0) + (row.capacity ?? 0))
  return [...sums]
}
// Reservierte Plätze stehen schon für sich.
const isLimited = (row) => row.capacity && row.parking_rule !== 'reserved' && row.restrictions_temporary?.length
const RULES = Object.keys(MANAGEMENT.values)
const ruleOf = ({ parking_rule: rule }) => (RULES.includes(rule) ? rule : 'other')
// „Kostenlos“ allein wäre falsch, wenn dort tagsüber Ladezone oder Halteverbot ist.
const ruleName = (row) =>
  `${MANAGEMENT.values[ruleOf(row)][0]}${isLimited(row) ? ', aber zeitweise eingeschränkt' : ''}`

function summary(section) {
  const count = places(section.capacity)
  if (kindOf(section) !== 'unknown') return `${count} auf ${number(section.length_m)} m Straße`
  return section.capacity ? `${count} bekannt, Parken überwiegend nicht erfasst` : 'Parken überwiegend nicht erfasst'
}

const waysOf = (rows) => [...new Set(rows.flatMap(({ way_ids: ways }) => ways))].map((id) => `way/${id}`)

/** Aufklappbare Liste der Ways und eigens erfassten Parkflächen, je mit den Stellplätzen aus ihren Angaben */
function sources(rows) {
  const ways = waysOf(rows)
  const counts = new Map(ways.map((object) => [object, 0]))
  for (const { way_id: way, area_id: area, node_id: node, capacity } of rows) {
    if (!way) continue // Seite ohne Parkstreifen
    const object = node ? `node/${node}` : area ? `${area < 0 ? 'relation' : 'way'}/${Math.abs(area)}` : `way/${way}`
    counts.set(object, (counts.get(object) ?? 0) + (capacity ?? 0))
  }
  // Bei einem einzigen Way stünde hier nur noch einmal der Verweis der Zeile darüber.
  if (counts.size === 1) return []
  const isWay = ([object]) => ways.includes(object)
  const isNode = ([object]) => object.startsWith('node/')
  const groups = [
    ['OSM-Way', 'OSM-Ways', [...counts].filter(isWay)],
    ['Parkfläche', 'Parkflächen', [...counts].filter((entry) => !isWay(entry) && !isNode(entry))],
    ['Einzelpunkt', 'Einzelpunkte', [...counts].filter(isNode)],
  ].filter(([, , found]) => found.length)
  const nameOf = ([one, many, { length }]) => (length === 1 ? one : many)
  return [element('details', {},
    element('summary', { textContent: `Aus ${groups.map((group) => `${number(group[2].length)} ${nameOf(group)}`).join(', ')}` }),
    ...groups.flatMap((group) => [
      ...(groups.length > 1 ? [element('h4', { textContent: nameOf(group) })] : []),
      element('ul', {}, ...group[2].map(([object, count]) =>
        element('li', {}, osmLink(object, object.split('/')[1]), count ? `: ${places(count)}` : ''))),
    ]))]
}

/** Inhalt des Fensters. `rows` sind Seiten und Parkstreifen, sie fehlen, wenn die API nicht antwortet. */
function describe(section, rows, place, points) {
  const { capacity, capacity_estimated: calculated } = section
  const table = (caption, entries) => element('table', {}, element('caption', { textContent: caption }),
    element('tbody', {}, ...entries.map(([name, count]) => element('tr', {},
      element('th', { scope: 'row', textContent: name }), element('td', { className: 'number', textContent: number(count) })))))
  const origin = calculated
    ? `${calculated === capacity ? 'Alle' : number(calculated)} aus der Länge berechnet.` : 'Anzahl aus OpenStreetMap.'
  const density = kindOf(section) === 'some' ? `${number(section.capacity_per_100_m)} je 100 m Straße. ` : ''
  const counted = (rows ?? []).filter((row) => row.capacity)
    .sort((a, b) => RULES.indexOf(ruleOf(a)) - RULES.indexOf(ruleOf(b)) || !!isLimited(a) - !!isLimited(b))
  const limited = counted.filter(isLimited)
  return element('div', {},
    element('h3', { textContent: titleOf(section) }),
    element('p', { textContent: summary(section) }),
    ...(capacity ? [element('p', { className: 'muted', textContent:
      `${density}${origin}` })] : []),
    ...(counted.length ? [table('Straßenseiten', sumBy(rows, sideName)), table('Bewirtschaftung', sumBy(counted, ruleName))] : []),
    ...(limited.length ? [
      element('h4', { textContent: 'Zeitweise eingeschränkt' }),
      element('ul', {}, ...sumBy(limited, timesOf).sort(([, a], [, b]) => b - a)
        .map(([text, count]) => element('li', { textContent: `${places(count)}: ${text}` }))),
    ] : []),
    ...(rows?.length ? [
      ...links(waysOf(rows), `${items(SOURCE)}?${new URLSearchParams({ id: section.id })}`, place, points),
      ...sources(rows),
    ] : []),
    ...(rows ? [] : [element('p', { className: 'muted', textContent: 'Weitere Angaben lassen sich gerade nicht laden.' })]))
}

const detailsOf = (id) =>
  getJson(`${base}api/functions/api.street_section_details/items.json?${new URLSearchParams({ section_id: id, limit: 10000 })}`)

// ---- Ansicht

/**
 * `source` ist die Quelle der Kacheln, `strips` sind die Ebenen der Parkstreifen. Sie weichen den Straßen.
 * `chosen` läuft nach der Wahl einer Ansicht, `shown`, sobald die Karte sie zeigt.
 */
export function comparison({ map, loaded, source, strips, isStripsOn, showPopup, chosen: viewChosen, shown: viewShown }) {
  const input = (value) => document.querySelector(`[name="view"][value="${value}"]`)
  const isOn = () => input('streets').checked
  // Ohne Straßen bleiben die Parkstreifen stehen, sonst wäre die Karte leer.
  const isShown = () => isOn() && isReady
  let loading
  let isReady = false
  let problem = ''
  let isDark = false // Luftbild im Hintergrund
  let searchedWidth // Breite der gesuchten Straße bei den Parkstreifen
  let chosen // Kennung des ausgewählten Abschnitts

  async function load() {
    const url = new URL(items(SOURCE))
    url.search = new URLSearchParams({ limit: 1, transform: 'ST_Centroid' })
    const { features } = await getJson(url)
    if (!features?.length) return false
    await loaded
    map.addSource(SOURCE, source)
    // Unter den Parkstreifen, damit Hinweise und andere Ebenen obenauf liegen
    for (const each of LINES) map.addLayer(each, strips[0])
    for (const id of CLICKABLE) {
      map.on('mouseenter', id, () => (map.getCanvas().style.cursor = 'pointer'))
      map.on('mouseleave', id, () => (map.getCanvas().style.cursor = ''))
    }
    $('street-legend').replaceChildren(...legend())
    map.on('zoom', () => scaleLegend(map))
    map.on('zoomend', showKey)
    scaleLegend(map)
    isReady = true
    showDark()
    return true
  }

  /** Legende oder der Grund, warum keine Straßen zu sehen sind */
  function showKey() {
    const isFar = isShown() && map.getZoom() < source.minzoom
    $('street-key').hidden = !isShown() || isFar
    const text = !isOn() ? '' : isFar ? 'Näher heranzoomen, dann erscheinen die Straßen.' : problem
    if ($('street-note').textContent !== text) $('street-note').textContent = text
  }

  function showDark() {
    map.setPaintProperty('street_some_edge', 'line-color', isDark ? COLORS.white : COLORS.dark)
    map.setPaintProperty('street_none_edge', 'line-opacity', isDark ? 0.9 : 0)
  }

  async function show() {
    if (isOn() && !isReady) {
      problem = 'Straßen werden geladen …'
      showKey()
      try {
        const isFound = await (loading ??= load())
        problem = isFound ? '' : 'Diese Ansicht ist noch nicht berechnet, die Karte zeigt weiter die Parkstreifen.'
        if (!isFound) loading = undefined
      } catch (error) {
        loading = undefined
        console.error(error)
        problem = 'Die Straßen lassen sich gerade nicht laden, die Karte zeigt weiter die Parkstreifen.'
      }
    }
    showKey()
    await loaded
    document.body.classList.toggle('streets', isShown())
    const visibility = (on) => (on ? 'visible' : 'none')
    for (const id of strips) map.setLayoutProperty(id, 'visibility', visibility(isStripsOn() && !isShown()))
    // Die gesuchte Straße muss hinter den breiten Linien hervorschauen.
    searchedWidth ??= map.getPaintProperty('street', 'line-width')
    map.setPaintProperty('street', 'line-width', isShown() ? zoomed(34) : searchedWidth)
    if (isReady) for (const { id } of LINES) map.setLayoutProperty(id, 'visibility', visibility(isShown()))
    viewShown()
  }

  function choose(id) {
    chosen = id
    for (const layer of CHOSEN) map.setFilter(layer, only(id))
  }

  for (const value of ['strips', 'streets']) {
    input(value).addEventListener('change', () => {
      if (isReady) choose()
      viewChosen()
      show()
    })
  }
  if (new URLSearchParams(location.search).get('ansicht') === 'strassen') {
    input('streets').checked = true
    show()
  }

  return {
    isOn,
    isShown,
    onDark(value) {
      isDark = value
      if (isReady) showDark()
    },
    /** Abschnitt an dieser Stelle */
    at: (box) => (isShown() ? map.queryRenderedFeatures(box, { layers: CLICKABLE })[0]?.properties : undefined),
    title: titleOf,
    async open(section, lngLat) {
      choose(section.id)
      const rows = await detailsOf(section.id).catch((error) => console.error(error))
      // Inzwischen kann etwas anderes gewählt sein.
      if (chosen !== section.id || !isOn()) return
      // Eine Straße kann in mehreren Kacheln liegen, jede enthält nur ihr Stück.
      const pieces = map.querySourceFeatures(SOURCE, { sourceLayer: `api.${SOURCE}`, filter: only(section.id) })
        .map(({ geometry }) => geometry)
      const ends = [[section.from_lon, section.from_lat], [section.to_lon, section.to_lat]]
      const points = [...ends, ...pieces.flatMap(linesOf).flat()]
      const popup = showPopup(lngLat, describe(section, rows, lngLat.toArray(), points))
      choose(section.id)
      const arrange = () => placeBeside(map, popup, pieces)
      arrange()
      // Aufgeklappt ist das Fenster höher und könnte unten aus der Karte ragen.
      popup.getElement().querySelector('details')?.addEventListener('toggle', arrange)
      popup.on('close', () => chosen === section.id && choose())
    },
    drop: () => isReady && choose(),
  }
}
