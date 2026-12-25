// Kennung je Kachel: Sie wechselt, sobald sich Daten in der Kachel geändert haben (ADR 0023). Die Links dazu
// schreibt die Pipeline (src/parkraum/tile_version.py).
import fs from 'fs'

const ROOT = '/srv/downloads/.tile-version'
const MAX_ZOOM = 15 // feinste Zoomstufe in changed_tiles.sql
const STATISTICS = /(^|,)(api\.(statistics|street|region)|processing\.boundaries_stats)(,|$)/
const HOUR = 3600 * 1000

function marker(path) {
  try {
    return fs.readlinkSync(path)
  } catch (error) {
    return '' // seit dem letzten vollständigen Wechsel unverändert
  }
}

function version(r) {
  const base = marker(`${ROOT}/current`)
  const tile = r.uri.match(/^\/tiles\/(.+)\/(\d{1,2})\/(\d{1,9})\/(\d{1,9})\.pbf$/)
  if (!base || !tile) return base
  const zoom = Number(tile[2])
  const scale = Math.pow(2, Math.max(zoom - MAX_ZOOM, 0))
  const x = Math.floor(Number(tile[3]) / scale)
  const y = Math.floor(Number(tile[4]) / scale)
  const changed = marker(`${ROOT}/${base}/${Math.min(zoom, MAX_ZOOM)}/${x}/${y}`)
  const statistics = STATISTICS.test(tile[1]) ? marker(`${ROOT}/${base}/statistics`) : ''
  return `${base}.${changed}.${statistics}`
}

// Mit der Stunde darin holt der Browser jede Kachel ab und zu neu. Bricht die Pipeline genau zwischen
// Ergebnis und Kennung ab, bliebe seine Kopie sonst für immer alt.
function etag(r) {
  const current = r.variables.tile_version
  return current ? `W/"${current}.${Math.floor(Date.now() / HOUR)}"` : ''
}

function known(r) {
  const current = r.variables.tile_etag
  return current && (r.headersIn['If-None-Match'] || '').includes(current) ? '1' : ''
}

export default { version, etag, known }
