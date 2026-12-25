// Zählt Anfragen für Prometheus (ADR 0029): Art, Status und Dauer, aber keine Adressen von Besuchern.
const BUCKETS = [0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10]
const TYPES = {
  parkraum_http_requests_total: 'counter',
  parkraum_http_sent_bytes_total: 'counter',
  parkraum_http_request_seconds: 'histogram',
}
const KINDS = ['Kacheln', 'API', 'Downloads', 'Seiten']
const REJECTED = ['403', '429', '4xx', '5xx']
// Prüfungen des eigenen Betriebs sind keine Besuche.
const OWN = /^(parkraum-monitor|Blackbox)/

function kind(uri) {
  if (/^\/tiles\/.+\.pbf$/.test(uri)) return 'Kacheln'
  if (uri.startsWith('/api/')) return 'API'
  if (uri.startsWith('/export/')) return 'Downloads'
  return 'Seiten'
}

// Steht als Bedingung an einem Protokoll, das nie schreibt: So läuft es am Ende jeder Anfrage.
function count(r) {
  if (r.remoteAddress === '127.0.0.1' || OWN.test(r.headersIn['User-Agent'] || '')) return ''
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

function show(r) {
  prepare()
  const lines = ngx.shared.metrics.items().map((item) => `${item[0]} ${item[1]}`).sort()
  const types = Object.keys(TYPES).map((name) => [name, TYPES[name]])
  const text = types.map((type) => {
    const own = lines.filter((line) => line.startsWith(type[0]))
    return [`# TYPE ${type[0]} ${type[1]}`].concat(own).join('\n')
  })
  r.headersOut['Content-Type'] = 'text/plain; version=0.0.4'
  r.return(200, `${text.join('\n')}\n`)
}

export default { count, show }
