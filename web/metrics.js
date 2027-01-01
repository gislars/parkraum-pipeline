// Zählt Anfragen (ADR 0029) und die Nutzung der Seiten (ADR 0039) für Prometheus, aber keine Adressen von Besuchern.
import fs from 'fs'

const BUCKETS = [0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10]
const TYPES = {
  parkraum_http_requests_total: 'counter',
  parkraum_http_sent_bytes_total: 'counter',
  parkraum_http_request_seconds: 'histogram',
  parkraum_visits_total: 'counter',
  parkraum_downloads_total: 'counter',
  parkraum_map_tiles_total: 'counter',
  parkraum_referrals_total: 'counter',
  parkraum_client_requests_total: 'counter',
  parkraum_client_seconds_total: 'counter',
  parkraum_client_bytes_total: 'counter',
  parkraum_bot_requests_total: 'counter',
  parkraum_bot_seconds_total: 'counter',
  parkraum_overload_total: 'counter',
  parkraum_active_addresses: 'gauge',
}
const KINDS = ['Kacheln', 'API', 'Downloads', 'Seiten']
const REJECTED = ['403', '429', '4xx', '5xx']
// Prüfungen des eigenen Betriebs sind keine Besuche.
const OWN = /^(parkraum-monitor|Blackbox)/

const DOWNLOADS = '/srv/downloads'
const PAGES = {
  '/': 'Startseite',
  '/index.html': 'Startseite',
  '/karte.html': 'Karte',
  '/regionen.html': 'Regionen',
  '/region.html': 'Region',
}
const REGION = /^[a-z0-9_-]+$/
// Bots mit eigener Zählung. Alle aus limits.conf stehen hier, dazu die üblichen Suchmaschinen und Vorschauen.
const BOTS = [
  'GPTBot', 'ClaudeBot', 'CCBot', 'Bytespider', 'Amazonbot', 'Reflectionbot', 'PerplexityBot', 'meta-externalagent',
  'SemrushBot', 'AhrefsBot', 'MJ12bot', 'DotBot', 'Barkrowler', 'SERankingBacklinksBot', 'DataForSeoBot', 'PetalBot',
  'Baiduspider', 'TFMBot', 'OusanBot', 'pircrawl', 'l9scan', 'zgrab', 'masscan', 'nuclei', 'nikto', 'sqlmap',
  'Googlebot', 'bingbot', 'Applebot', 'DuckDuckBot', 'YandexBot', 'OAI-SearchBot', 'facebookexternalhit',
]
const CRAWLER = /bot|crawl|spider|slurp|headless/i
// Diese Dateien laden die Seiten selbst oder sie begleiten nur einen Download.
const INTERNAL = /^(files|history)\.json$|\.txt$/
// Mit diesen Angaben leitet die Startseite zur Karte weiter, siehe index.html.
const TO_MAP = ['gebiet', 'strasse', 'flaeche', 'thema', 'ohne', 'ebenen']
// Den Verweis kann jeder erfinden. Darüber zählen neue Domains als „andere“, bis alte nach einem Tag verfallen.
const MAX_ORIGINS = 300
// Alles ausgeben, voreingestellt wären 1024 Einträge.
const ALL = 100000

function kind(uri) {
  if (/^\/tiles\/.+\.pbf$/.test(uri)) return 'Kacheln'
  if (uri.startsWith('/api/')) return 'API'
  if (uri.startsWith('/export/')) return 'Downloads'
  return 'Seiten'
}

/** Name eines Bots, der sich zu erkennen gibt. Unbekannte zählen gemeinsam, Namen kann jeder erfinden. */
function bot(r) {
  // Handys der Marke Cubot sind keine Bots.
  const agent = (r.headersIn['User-Agent'] || '').toLowerCase().replace('cubot', '')
  return BOTS.find((name) => agent.includes(name.toLowerCase())) || (CRAWLER.test(agent) ? 'andere' : '')
}

/** Zeit, die Kacheldienst und API gerechnet haben. Die ganze Dauer hinge auch an der Leitung des Besuchers. */
function serviceSeconds(r) {
  const times = (r.variables.upstream_response_time || '').split(/[,:]/).map(Number)
  return times.reduce((sum, time) => sum + (time || 0), 0)
}

/** Einbindungen auf fremden Websites laden Kacheln und API im Browser ihrer Besucher, ohne unsere Seiten zu öffnen. */
function client(r) {
  const mode = r.headersIn['Sec-Fetch-Mode']
  if (!mode) return 'Programme'
  return mode !== 'navigate' && r.headersIn['Sec-Fetch-Site'] === 'cross-site' ? 'Andere Websites' : 'Browser'
}

/** Last durch eigene Seiten, fremde Websites, Bots und übrige Programme wie QGIS, Skripte oder getarnte Bots. */
function countClient(r, name) {
  const store = ngx.shared.visits
  const label = `client="${name ? 'Bots' : client(r)}",kind="${kind(r.uri)}"`
  const seconds = serviceSeconds(r)
  store.incr(`parkraum_client_requests_total{${label}}`, 1, 0)
  store.incr(`parkraum_client_seconds_total{${label}}`, seconds, 0)
  store.incr(`parkraum_client_bytes_total{${label}}`, Number(r.variables.bytes_sent), 0)
  // Die Obergrenze für alle zusammen (ADR 0030) hat gegriffen, auch wenn der Besucher stattdessen eine alte Kachel bekam.
  if (/503/.test(`${r.variables.status} ${r.variables.upstream_status || ''}`)) store.incr(`parkraum_overload_total{kind="${kind(r.uri)}"}`, 1, 0)
  // Bots mit tausenden Adressen fallen an deren Anzahl auf. Die Adressen verfallen nach 5 Minuten.
  if (r.variables.client) ngx.shared.active.set(r.variables.client, 1)
  if (!name) return
  const rejected = /^(403|429)$/.test(r.variables.status) ? 'ja' : 'nein'
  store.incr(`parkraum_bot_requests_total{bot="${name}",rejected="${rejected}"}`, 1, 0)
  store.incr(`parkraum_bot_seconds_total{bot="${name}"}`, seconds, 0)
}

/** Nur vorhandene Regionen, sonst legte jeder erfundene Name eine neue Zählung an. */
function known(name) {
  if (!REGION.test(name)) return ''
  try {
    return fs.statSync(`${DOWNLOADS}/${name}`).isDirectory() ? name : ''
  } catch (error) {
    return ''
  }
}

/** Verweisende Domain ohne Pfad, leer innerhalb der eigenen Website. */
function origin(r) {
  const referrer = r.headersIn.Referer
  if (!referrer) return 'direkt'
  const found = referrer.toLowerCase().match(/^https?:\/\/([^/:?#]+)/)
  if (!found) return 'andere'
  if (found[1] === (r.headersIn.Host || '').toLowerCase().split(':')[0]) return ''
  const domain = found[1].replace(/^www\./, '')
  return domain.length < 80 && /^([a-z0-9-]+\.)+[a-z][a-z0-9-]+$/.test(domain) ? domain : 'andere'
}

/** Region einer Kachel nach ihrer Mitte. Überlappen sich Rechtecke, gilt das kleinste: Berlin vor Brandenburg. */
function regionOfTile(zoom, x, y) {
  const scale = Math.pow(2, zoom)
  const lon = (360 * (x + 0.5)) / scale - 180
  const lat = (Math.atan(Math.sinh(Math.PI * (1 - (2 * (y + 0.5)) / scale))) * 180) / Math.PI
  const boxes = JSON.parse(ngx.shared.regions.get('boxes') || '[]')
  const found = boxes.find((box) => lon >= box[1] && lat >= box[2] && lon <= box[3] && lat <= box[4])
  return found ? found[0] : ''
}

/** Nur die eigene Karte und nur ihre wichtigste Ebene, sonst zählte derselbe Ausschnitt mehrfach. */
function countMapTile(r) {
  const tile = r.uri.match(/^\/tiles\/api\.segment\/(\d{1,2})\/(\d{1,9})\/(\d{1,9})\.pbf$/)
  if (!tile || r.headersIn['Sec-Fetch-Site'] !== 'same-origin') return
  const region = regionOfTile(Number(tile[1]), Number(tile[2]), Number(tile[3]))
  ngx.shared.visits.incr(`parkraum_map_tiles_total{region="${region}"}`, 1, 0)
}

function countVisit(r, page) {
  // Das schicken Browser beim Öffnen einer Seite von selbst mit, die meisten Skripte nicht.
  if (r.headersIn['Sec-Fetch-Mode'] !== 'navigate' || /prefetch/.test(r.headersIn['Sec-Purpose'] || '')) return
  const from = origin(r)
  let region = ''
  if (page === 'Region') region = known(String(r.args.name))
  // Alte Links zur Karte öffnen gleich darauf die Karte und zählen dort. Nur hier ist noch bekannt, woher sie kommen.
  if (page !== 'Startseite' || !TO_MAP.some((name) => name in r.args)) {
    ngx.shared.visits.incr(`parkraum_visits_total{page="${page}",region="${region}"}`, 1, 0)
  }
  if (!from) return
  const store = ngx.shared.origins
  const key = (name) => `parkraum_referrals_total{origin="${name}"}`
  store.incr(key(store.has(key(from)) || store.size() < MAX_ORIGINS ? from : 'andere'), 1, 0)
}

/** Vom ersten bis zum letzten Byte: So laden manche Programme eine Datei mit Status 206. */
function isWhole(r) {
  const range = (r.variables.sent_http_content_range || '').match(/^bytes 0-(\d+)\/(\d+)$/)
  return Boolean(range) && Number(range[1]) + 1 === Number(range[2])
}

function countUse(r) {
  const status = String(r.variables.status)
  if (r.method !== 'GET') return
  if (PAGES[r.uri]) {
    if (status === '200' || status === '304') countVisit(r, PAGES[r.uri])
    return
  }
  if (status === '200' || status === '304') countMapTile(r)
  const file = r.uri.match(/^\/export\/([a-z0-9_-]+)\/([^/]+)$/)
  // Fortgesetzte Downloads haben ebenfalls den Status 206 und zählen nicht noch einmal.
  if (!file || INTERNAL.test(file[2]) || !(status === '200' || (status === '206' && isWhole(r)))) return
  const name = file[2].replace(`_${file[1]}.`, '.').replace(/[^\w.-]/g, '')
  const complete = r.variables.request_completion === 'OK' ? 'ja' : 'nein'
  ngx.shared.visits.incr(`parkraum_downloads_total{region="${file[1]}",file="${name}",complete="${complete}"}`, 1, 0)
}

// Steht als Bedingung an einem Protokoll, das nie schreibt: So läuft es am Ende jeder Anfrage.
function count(r) {
  if (r.remoteAddress === '127.0.0.1') return ''
  if (OWN.test(r.headersIn['User-Agent'] || '')) {
    // Den Namen kann auch ein Bot benutzen. Über den Reverse Proxy zählt die Last deshalb mit.
    if (r.headersIn['X-Real-IP']) countClient(r, '')
    return ''
  }
  const v = r.variables
  const store = ngx.shared.metrics
  const label = `kind="${kind(r.uri)}"`
  const seconds = Number(v.request_time)
  // Gesperrte Bots und überschrittene Limits einzeln (ADR 0030)
  const status = /^(403|429)$/.test(v.status) ? v.status : `${String(v.status)[0]}xx`
  const cache = v.upstream_cache_status || (v.status === '304' ? 'BROWSER' : 'NONE')
  store.incr(`parkraum_http_requests_total{${label},status="${status}",cache="${cache}"}`, 1, 0)
  store.incr(`parkraum_http_sent_bytes_total{${label}}`, Number(v.bytes_sent), 0)
  store.incr(`parkraum_http_request_seconds_sum{${label}}`, seconds, 0)
  store.incr(`parkraum_http_request_seconds_count{${label}}`, 1, 0)
  // Auch leere Fächer anlegen, sonst rechnet Prometheus falsche Quantile.
  BUCKETS.forEach((limit) => {
    store.incr(`parkraum_http_request_seconds_bucket{${label},le="${limit}"}`, seconds <= limit ? 1 : 0, 0)
  })
  store.incr(`parkraum_http_request_seconds_bucket{${label},le="+Inf"}`, 1, 0)
  const name = bot(r)
  countClient(r, name)
  if (!name) countUse(r)
  return ''
}

// Mit 0 anlegen, sonst fehlt der erste Schwall nach einem Neustart: Prometheus sieht nur Anstiege.
function prepare() {
  const store = ngx.shared.metrics
  const add = (type, status, cache) =>
    store.add(`parkraum_http_requests_total{kind="${type}",status="${status}",cache="${cache}"}`, 0)
  KINDS.forEach((type) => REJECTED.forEach((status) => add(type, status, 'NONE')))
  ;['4xx', '5xx'].forEach((status) => add('Kacheln', status, 'MISS'))
}

/** Auch Regionen ohne einen einzigen Besuch sollen in der Übersicht stehen. */
function prepareRegions() {
  let names = []
  try {
    names = fs.readdirSync(DOWNLOADS).filter(known)
  } catch (error) {
    // Vor dem ersten Lauf der Downloads fehlt der Ordner.
  }
  names.forEach((name) => {
    ngx.shared.visits.add(`parkraum_visits_total{page="Region",region="${name}"}`, 0)
    ngx.shared.visits.add(`parkraum_map_tiles_total{region="${name}"}`, 0)
  })
  const boxes = names.map(box).filter((found) => found)
  const size = (found) => (found[3] - found[1]) * (found[4] - found[2])
  ngx.shared.regions.set('boxes', JSON.stringify(boxes.sort((a, b) => size(a) - size(b))))
}

/** Name, Westen, Süden, Osten und Norden. Steht am Anfang der Datei, die Grenze selbst hat mehrere Megabyte. */
function box(name) {
  let file
  try {
    file = fs.openSync(`${DOWNLOADS}/${name}/region_${name}.geojson`)
    const start = Buffer.alloc(1024)
    fs.readSync(file, start, 0, 1024, 0)
    const found = start.toString().match(/"BOX\(([-\d.]+) ([-\d.]+),([-\d.]+) ([-\d.]+)\)"/)
    return found && [name].concat(found.slice(1, 5).map(Number))
  } catch (error) {
    return null // Datei fehlt noch: Die Karte zählt dort ohne Region.
  } finally {
    if (file !== undefined) fs.closeSync(file)
  }
}

/** Neues erscheint einmal mit 0: Prometheus sieht nur Anstiege, der erste Besuch ginge sonst verloren. */
function visits(r) {
  // Ein Abruf von Hand soll die 0 nicht verbrauchen.
  if (!/^Prometheus/.test(r.headersIn['User-Agent'] || '')) return usage()
  const shown = ngx.shared.shown
  return usage().map((item) => {
    const isNew = !shown.has(item[0])
    shown.set(item[0], 1)
    return [item[0], isNew ? 0 : item[1]]
  })
}

const usage = () => ngx.shared.visits.items(ALL).concat(ngx.shared.origins.items(ALL))

function show(r) {
  prepare()
  prepareRegions()
  ;['Kacheln', 'API'].forEach((type) => ngx.shared.visits.add(`parkraum_overload_total{kind="${type}"}`, 0))
  const active = [['parkraum_active_addresses', ngx.shared.active.size()]]
  const lines = ngx.shared.metrics.items(ALL).concat(visits(r), active).map((item) => `${item[0]} ${item[1]}`).sort()
  const types = Object.keys(TYPES).map((name) => [name, TYPES[name]])
  const text = types.map((type) => {
    const own = lines.filter((line) => line.startsWith(type[0]))
    return [`# TYPE ${type[0]} ${type[1]}`].concat(own).join('\n')
  })
  r.headersOut['Content-Type'] = 'text/plain; version=0.0.4'
  r.return(200, `${text.join('\n')}\n`)
}

export default { count, show }
