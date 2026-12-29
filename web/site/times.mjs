// Zeiten und Dauern aus OSM-Tags in Worten, für die Fenster der Karte
import { LIMITS } from './common.mjs'

const DAYS = {
  Mo: 'Mo', Tu: 'Di', We: 'Mi', Th: 'Do', Fr: 'Fr', Sa: 'Sa', Su: 'So', PH: 'Feiertag', SH: 'Schulferien', off: 'nicht',
}
const UNITS = {
  minute: ['Minute', 'Minuten'],
  hour: ['Stunde', 'Stunden'],
  day: ['Tag', 'Tage'],
  week: ['Woche', 'Wochen'],
  month: ['Monat', 'Monate'],
}
const STAYS = { yes: 'Dauer nicht erfasst', no: 'keine', unlimited: 'unbegrenzt' }

/** Listen kommen in Kacheln als Text an: {charging,time_limited} */
export const listOf = (value) =>
  Array.isArray(value) ? value : (value ?? '').replace(/[{}"]/g, '').split(',').filter(Boolean)

const limitName = (value) => LIMITS[value.replace(/_only$/, '')] ?? value
const GLUE = '\u2060' // Hält „07:00–18:00“ in einer Zeile.
const inWords = (times) =>
  times
    .replace(/\b(Mo|Tu|We|Th|Fr|Sa|Su|PH|SH|off)\b/g, (day) => DAYS[day])
    .replace(/,\s*(?=\d)/g, ' und ')
    .replace(/,(?=\S)/g, ', ')
    .replace(/stay\s*<\s*/g, 'Parkdauer unter ')
    .replace(/(\w)-(?=\w)/g, `$1–${GLUE}`)
    // Tag und Uhrzeit gehören zusammen.
    .replace(/([A-Za-z]) (?=\d)/g, '$1\u00a0')
/** Zeiträume in Worten, je Regel ein Eintrag */
const periods = (times) => times.split(';').map((each) => inWords(each.trim())).filter(Boolean)

/** „1.5 hours“ wird zu „1,5 Stunden“. Was keiner üblichen Angabe entspricht, bleibt wie in OSM. */
export const duration = (text) =>
  STAYS[text] ??
  text?.replace(/(\d+(?:\.\d+)?)\s*(minute|hour|day|week|month)s?\b/g, (_, count, unit) =>
    `${Number(count).toLocaleString('de-DE')} ${UNITS[unit][Number(count) === 1 ? 0 : 1]}`)
    .replace(/@\s*\(([^)]*)\)/g, (_, times) => inWords(times))

const conditions = (text) => [...(text ?? '').matchAll(/([a-z_]+)\s*@\s*\(([^)]*)\)/g)]
const CLOSED = ['no', 'customers', 'permit', 'private']

/**
 * „no_stopping @ (Mo-Fr 07:00-18:00)“ wird zu „absolutes Halteverbot“ mit „Mo–Fr 07:00–18:00“, je Einschränkung ein
 * Eintrag mit `name` und `times`.
 */
export function timesOf(p) {
  const found = conditions(p.restriction_conditional).map(([, value, times]) => ({ name: limitName(value), times: periods(times) }))
  const missing = [...new Set(listOf(p.restrictions_temporary).map(limitName))].filter((name) => !found.some((each) => each.name === name))
  const stay = p.maxstay_conditional ?? p.maxstay
  // Ein Behindertenparkplatz auf Zeit ist in dieser Zeit für alle anderen gesperrt.
  const closed = conditions(p.access_conditional).filter(([, value]) => CLOSED.includes(value)).flatMap(([, , times]) => periods(times))
  const elsewhere = ['Zeiten siehe OpenStreetMap'] // in einem Tag, den die Daten nicht enthalten
  return [...found, ...missing.map((name) => {
    if (name === LIMITS.time_limited) return { name, times: stay ? [duration(stay)] : elsewhere }
    return { name, times: closed.length ? closed : elsewhere }
  })]
}

const WEEK = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su']
const [MIDNIGHT, DAY_END] = ['00:00', '24:00']

/** Freie Zeiten je Wochentag. Leer, wenn etwas anderes als Tage und Uhrzeiten dasteht. */
function freeTimes(text) {
  const free = WEEK.map(() => [])
  let isFreeOnHolidays = false
  for (const rule of text.split(';').map((each) => each.trim()).filter(Boolean)) {
    const [, days, times] = rule.match(/^((?:[A-Z][a-zH](?:-[A-Z][a-z])?,?\s*)*)((?:\d\d:\d\d-\d\d:\d\d(?:,\s*)?)*)$/) ?? []
    if (!days && !times) return undefined
    const spans = times ? times.split(/,\s*/).filter(Boolean).map((span) => span.split('-')) : [[MIDNIGHT, DAY_END]]
    if (spans.some(([from, to]) => from >= to || to > DAY_END)) return undefined // über Mitternacht
    for (const part of days.trim() ? days.trim().split(/,\s*/).filter(Boolean) : ['Mo-Su']) {
      if (part === 'PH' && !times) {
        isFreeOnHolidays = true
        continue
      }
      const [from, to = from] = part.split('-').map((day) => WEEK.indexOf(day))
      if (from < 0 || to < from) return undefined
      // Wie in OSM ersetzt eine spätere Regel die frühere für denselben Tag.
      for (let day = from; day <= to; day++) free[day] = spans
    }
  }
  return { free, isFreeOnHolidays }
}

/** Gegenteil der freien Zeiten: „Mo–Fr 09:00–20:00“ */
function chargedTimes(text) {
  const found = freeTimes(text)
  if (!found) return undefined
  const groups = [] // aufeinanderfolgende Tage mit denselben Zeiten
  found.free.forEach((spans, day) => {
    const charged = []
    let start = MIDNIGHT
    for (const [from, to] of spans.toSorted(([a], [b]) => (a < b ? -1 : 1))) {
      if (from > start) charged.push(`${start}-${from}`)
      if (to > start) start = to
    }
    if (start < DAY_END) charged.push(`${start}-${DAY_END}`)
    const times = charged.join(',')
    if (groups.at(-1)?.times === times) groups.at(-1).to = day
    else groups.push({ from: day, to: day, times })
  })
  const lines = groups.filter(({ times }) => times).map(({ from, to, times }) => {
    const days = from === 0 && to === 6 ? 'täglich' : WEEK[from] + (to > from ? `-${WEEK[to]}` : '')
    return times === `${MIDNIGHT}-${DAY_END}` ? `${inWords(days)} ganztägig` : inWords(`${days} ${times}`)
  })
  return lines.length ? [...lines, ...(found.isFreeOnHolidays ? ['nicht an Feiertagen'] : [])] : undefined
}

/** Wann Parken etwas kostet. In OSM steht meist das Gegenteil, die gebührenfreie Zeit: „no @ (Mo-Fr 00:00-09:00; Sa-Su)“. */
export function feeTimes({ fee, fee_conditional: conditional }) {
  const found = conditions(conditional)
  if (fee === 'yes' && found.length === 1 && found[0][1] === 'no') {
    const charged = chargedTimes(found[0][2])
    if (charged) return charged
  }
  return found.filter(([, value]) => value === 'yes' || value === 'no')
    .flatMap(([, value, times]) => periods(times).map((each) => (value === 'yes' ? each : `gebührenfrei ${duration(each)}`)))
}
