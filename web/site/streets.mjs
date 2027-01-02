// Ansicht „Stellplätze je Straße“: Stellplätze je 100 m von Kreuzung zu Kreuzung (ADR 0037)
import SETTINGS from './density.mjs'
import { keepBeside, linesOf } from './beside.mjs'
import COLORS from './colors.mjs'
import { $, LIMITS, MANAGEMENT, asDialog, base, coverage, element, getJson, items, number, replaceContent, swatch } from './common.mjs'
import { links, osmId, osmLink } from './links.mjs'
import { streetNumbers } from './numbers.mjs'
import { sideName } from './sides.mjs'
import { feeTimes, listOf, timesOf } from './times.mjs'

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

const places = (count) => `${number(count)} ${count === 1 ? 'Stellplatz' : 'Stellplätze'}`

/** „Uthmannstraße bis Kienitzer Straße“, von West nach Ost oder von Nord nach Süd gelesen, leer ohne Querstraße */
function reachOf(section) {
  const dx = (section.to_lon - section.from_lon) * Math.cos((section.from_lat * Math.PI) / 180)
  const dy = section.to_lat - section.from_lat
  const isForward = Math.abs(dx) >= Math.abs(dy) ? dx >= 0 : dy <= 0
  const ends = [section.from_street, section.to_street]
  const [from, to] = isForward ? ends : ends.reverse()
  if (from && from === to) return `bei ${from}`
  if (from && to) return `${from} bis ${to}`
  return from || to ? `an ${from ?? to}` : ''
}
const titleOf = (section) => [section.name ?? NO_NAME, reachOf(section)].filter(Boolean).join(', ')

const sumBy = (rows, key) => {
  const sums = new Map()
  for (const row of rows) sums.set(key(row), (sums.get(key(row)) ?? 0) + (row.capacity ?? 0))
  return [...sums]
}
// Reservierte Plätze stehen schon für sich.
const isLimited = (row) => row.capacity && row.parking_rule !== 'reserved' && row.restrictions_temporary?.length
const RULES = Object.keys(MANAGEMENT.values)
const ruleOf = ({ parking_rule: rule }) => (RULES.includes(rule) ? rule : 'other')
const isPartial = ({ coverage_percent: percent }) => (percent ?? 100) < 100

/** Die beiden wichtigsten Zahlen. Das Farbfeld ist das der Legende. */
function figures(section) {
  const kind = kindOf(section)
  const { capacity, capacity_per_100_m: density } = section
  if (!capacity) return element('p', { className: 'figures', textContent: kind === 'unknown' ? 'Parken nicht erfasst' : 'Keine Stellplätze' })
  const least = isPartial(section) ? ['mindestens '] : [] // Auf der übrigen Strecke kann es weitere geben.
  const figure = (count, text, ...mark) => element('span', {}, ...mark, ...least, element('b', { textContent: number(count) }), ` ${text}`)
  return element('p', { className: 'figures' },
    figure(capacity, capacity === 1 ? 'Stellplatz' : 'Stellplätze'),
    // Fehlt für die meisten Seiten eine Angabe, sagt die Dichte nichts aus.
    ...(kind === 'some'
      ? [figure(density, 'je 100 m', swatch(CLASSES.find(({ below }) => !below || density < below).color))] : []))
}

/** Woher die Zahlen kommen */
function origin({ length_m: length, capacity, capacity_estimated: calculated }) {
  const tagged = capacity - calculated
  const parts = [calculated && `${number(calculated)} aus der Länge berechnet`, tagged && `${number(tagged)} aus OpenStreetMap`]
  return [
    `${number(length)} m Straße.`,
    ...(capacity ? [`${parts.filter(Boolean).join(', ')}.`] : []),
  ].join(' ')
}

/** Stellplätze je Straßenseite. Ohne Angaben in OSM steht dort keine Null, die hieße „kein Parken“. */
function sidesOf(all) {
  // In Schleifen und Ringen hat eine Seite ohne Parkstreifen keine Himmelsrichtung. Zu zählen gibt es dort nichts.
  const rows = all.filter((row) => row.compass || row.is_median || row.capacity)
  const isUnknown = ({ coverage_percent: percent }) => (percent ?? 100) < SETTINGS.min_coverage
  return sumBy(rows, sideName).map(([name, count]) => {
    const same = rows.filter((row) => sideName(row) === name)
    if (count || !same.some(isUnknown)) return [name, count]
    return [name, same.every(isUnknown) ? 'nicht erfasst' : 'teils nicht erfasst']
  })
}

const TYPES = {
  living_street: 'verkehrsberuhigter Bereich', residential: 'Wohnstraße', unclassified: 'Nebenstraße',
  primary: 'Hauptstraße (primary)', secondary: 'Hauptstraße (secondary)', tertiary: 'Hauptstraße (tertiary)',
}

/** Stellplätze und Länge je Straßentyp, leer bei nur einem */
function typesOf(rows) {
  const types = Map.groupBy(rows, ({ highway }) => highway)
  if (types.size < 2) return []
  const lengthOf = (parts) =>
    [...new Map(parts.map(({ edge_id: id, length_m: length }) => [id, length])).values()].reduce((sum, each) => sum + each, 0)
  return [...types]
    .map(([type, parts]) => [type, sumBy(parts, () => '')[0][1], lengthOf(parts)])
    .sort(([, , a], [, , b]) => b - a)
    .map(([type, count, length]) =>
      [TYPES[type] ?? type, count, [element('div', { className: 'note', textContent: `${number(length)} m` })]])
}

/** Name der Parkregel. Bei reservierten Plätzen steht statt des Sammelbegriffs der Legende, wofür sie es sind. */
function ruleName(row) {
  const rule = ruleOf(row)
  // Diese beiden allein machen einen Platz nicht zu einem reservierten, siehe core.parking_rule().
  const reasons = rule !== 'reserved' ? []
    : listOf(row.restrictions).filter((name) => name !== 'time_limited' && name !== 'vehicle_restriction')
  return [...new Set(reasons.map((name) => LIMITS[name] ?? name))].join(', ') || MANAGEMENT.values[rule][0]
}

/** Parkregeln mit ihren Stellplätzen. Was nur zu bestimmten Zeiten gilt, steht direkt darunter. */
function rulesOf(counted) {
  const order = ([, [row]]) => RULES.indexOf(ruleOf(row))
  return [...Map.groupBy(counted, ruleName)]
    .sort((a, b) => order(a) - order(b))
    .map(([name, rows]) => {
      const fees = sumBy(rows, (row) => feeTimes(row).join('; '))
      const limits = sumBy(rows.filter(isLimited), (row) =>
        [sideName(row), ...timesOf(row).map(({ name: limit, times }) => `${limit} ${times.join('; ')}`)].join('\n'))
      const notes = [
        ...fees.filter(([text]) => text).map(([text, count]) =>
          [`${fees.length > 1 ? `${places(count)}: ` : ''}Gebühren ${text}`]),
        ...limits.sort(([, a], [, b]) => b - a).map(([text, count]) => {
          const [side, ...times] = text.split('\n')
          return [`${places(count)} zeitweise eingeschränkt, ${side}:`, ...times]
        }),
      ]
      return [name, sumBy(rows, () => '')[0][1], notes.map((lines) =>
        element('div', { className: 'note' }, ...lines.map((textContent) => element('div', { textContent }))))]
    })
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
  if (counts.size === 1) {
    const [kind, id] = osmId([...counts.keys()][0])
    return [element('p', { className: 'muted' }, `${kind} `, id)]
  }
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

/** Inhalt des Fensters. `rows` sind Seiten und Parkstreifen, ohne sie steht `pending` am Ende. */
function describe(section, rows, place, points, pending) {
  const table = (caption, entries) => element('table', {}, element('caption', { textContent: caption }),
    element('tbody', {}, ...entries.map(([name, count, notes = []]) => element('tr', {},
      element('th', { scope: 'row' }, name, ...notes),
      element('td', { className: 'number', textContent: typeof count === 'string' ? count : number(count) })))))
  const counted = (rows ?? []).filter((row) => row.capacity)
  const limited = counted.filter(isLimited).reduce((sum, { capacity }) => sum + capacity, 0)
  const types = typesOf(rows ?? [])
  const reach = reachOf(section)
  const line = (textContent) => element('p', { textContent })
  return element('div', {},
    element('h3', {}, section.name ?? NO_NAME),
    ...(reach ? [line(reach)] : []),
    figures(section),
    ...(isPartial(section) && section.capacity ? [line(`Parken nur zu ${coverage(section.coverage_percent)} erfasst.`)] : []),
    ...(limited ? [line(`${limited === section.capacity ? 'Alle' : `${number(limited)} davon`} zeitweise eingeschränkt.`)] : []),
    element('p', { className: 'muted', textContent: origin(section) }),
    ...(counted.length ? [table('Straßenseiten', sidesOf(rows)), table('Bewirtschaftung', rulesOf(counted))] : []),
    ...(counted.length && types.length ? [table('Straßentyp', types)] : []),
    ...(rows?.length ? [
      ...links(waysOf(rows), `${items(SOURCE)}?${new URLSearchParams({ id: section.id })}`, place, { points }),
      ...sources(rows),
    ] : []),
    ...(rows ? [] : pending))
}

const PATIENCE = 400 // Millisekunden, danach öffnet das Fenster mit dem, was die Karte schon weiß.
const TIMEOUT = 10_000
const detailsOf = (id) =>
  getJson(`${base}api/functions/api.street_section_details/items.json?${new URLSearchParams({ section_id: id, limit: 10000 })}`,
    { signal: AbortSignal.timeout(TIMEOUT) })

// ---- Ansicht

/**
 * `source` ist die Quelle der Kacheln, `strips` sind die Ebenen der Parkstreifen. Sie weichen den Straßen.
 * `chosen` läuft nach der Wahl einer Ansicht, `shown`, sobald die Karte sie zeigt, `save` nach dem Schalter der Zahlen,
 * `selected` mit dem Fenster eines Abschnitts.
 */
export function comparison({ map, loaded, source, strips, isLayerOn, showPopup, chosen: viewChosen, shown: viewShown, save, selected }) {
  const input = (value) => document.querySelector(`[name="view"][value="${value}"]`)
  const isOn = () => input('streets').checked
  // Ohne Straßen bleiben die Parkstreifen stehen, sonst wäre die Karte leer.
  const isShown = () => isOn() && isReady
  const numbers = streetNumbers({ map, isOn: isShown, isLayerOn, changed: save })
  let loading
  let isReady = false
  let showing // läuft, solange die gewählte Ansicht lädt
  let problem = ''
  let isDark = false // Luftbild im Hintergrund
  let searchedWidth // Breite der gesuchten Straße bei den Parkstreifen
  let chosen // Kennung des ausgewählten Abschnitts
  let request // zuletzt geöffnetes Fenster, ältere Antworten verfallen

  async function load() {
    const url = new URL(items(SOURCE))
    url.search = new URLSearchParams({ limit: 1, transform: 'ST_Centroid' })
    const { features } = await getJson(url)
    if (!features?.length) return false
    await loaded
    map.addSource(SOURCE, source)
    // Unter den Parkstreifen, damit Hinweise und andere Ebenen obenauf liegen
    for (const each of LINES) map.addLayer(each, strips[0])
    numbers.add('place') // über allen Ebenen, unter der eigenen Auswahl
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
    $('numbers-choice').hidden = !isShown()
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
    for (const id of strips) map.setLayoutProperty(id, 'visibility', visibility(isLayerOn('segment') && !isShown()))
    // Die gesuchte Straße muss hinter den breiten Linien hervorschauen.
    searchedWidth ??= map.getPaintProperty('street', 'line-width')
    map.setPaintProperty('street', 'line-width', isShown() ? zoomed(34) : searchedWidth)
    if (isReady) for (const { id } of LINES) map.setLayoutProperty(id, 'visibility', visibility(isShown()))
    numbers.show()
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
      showing = show()
    })
  }
  if (new URLSearchParams(location.search).get('ansicht') === 'strassen') {
    input('streets').checked = true
    showing = show()
  }

  return {
    isOn,
    isShown,
    hasNumbers: numbers.isChecked,
    layersChanged: numbers.show,
    onDark(value) {
      isDark = value
      if (isReady) showDark()
    },
    /** Abschnitt an dieser Stelle */
    at: (box) => (isShown() ? map.queryRenderedFeatures(box, { layers: CLICKABLE })[0]?.properties : undefined),
    title: titleOf,
    /** Wartet auf die gewählte Ansicht und sagt, ob sie Straßen zeigt. */
    async ready() {
      await showing
      return isShown()
    },
    /** Öffnet das Fenster eines Abschnitts. `whole` ist seine ganze Linie, wenn sie schon da ist. */
    open(section, lngLat, whole) {
      choose(section.id)
      const own = (request = {})
      // Eine Straße kann in mehreren Kacheln liegen, jede enthält nur ihr Stück.
      const pieces = whole ?? map.querySourceFeatures(SOURCE, { sourceLayer: `api.${SOURCE}`, filter: only(section.id) })
        .map(({ geometry }) => geometry)
      const ends = [[section.from_lon, section.from_lat], [section.to_lon, section.to_lat]]
      const points = [...ends, ...pieces.flatMap(linesOf).flat()]
      let popup
      let changed
      function show(rows, ...pending) {
        // Inzwischen kann etwas anderes gewählt oder das Fenster geschlossen sein.
        if (request !== own || chosen !== section.id || !isOn()) return
        const content = asDialog(describe(section, rows, lngLat.toArray(), points, pending), titleOf(section))
        if (popup) {
          replaceContent(popup, content)
          changed()
          return
        }
        popup = showPopup(lngLat, content)
        choose(section.id)
        changed = keepBeside(map, popup, pieces)
        popup.on('close', () => chosen === section.id && choose())
        selected(SOURCE, section, lngLat, popup)
      }
      const wait = () => show(undefined, element('p', { className: 'muted', role: 'status', textContent: 'Weitere Angaben werden geladen …' }))
      async function load() {
        const timer = setTimeout(wait, PATIENCE)
        try {
          show(await detailsOf(section.id))
        } catch (error) {
          console.error(error)
          const again = element('button', { type: 'button', textContent: 'Erneut versuchen' })
          again.addEventListener('click', () => {
            wait()
            load()
          })
          show(undefined,
            element('p', { role: 'status', textContent: 'Weitere Angaben lassen sich gerade nicht laden.' }),
            element('p', { className: 'links' }, again))
        } finally {
          clearTimeout(timer)
        }
      }
      return load()
    },
    drop: () => isReady && choose(),
  }
}
