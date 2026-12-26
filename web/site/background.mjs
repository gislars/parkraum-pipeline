// Hintergründe der großen Karte. Geladen wird nur, was gewählt ist: Jeder Anbieter sieht die IP-Adressen.
import { background, element, getJson, items } from './common.mjs'

const OSM = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a>, ODbL'
const raster = (url, maxzoom) => ({ type: 'raster', tileSize: 256, maxzoom, tiles: [url], attribution: OSM })

export const DEFAULT = 'basemap'
// Unter dem Luftbild liegt die graue Karte. Sie bleibt sichtbar, wo es keines gibt.
export const BACKGROUNDS = {
  basemap: { label: 'basemap.de grau', source: background },
  luftbild: { label: 'Luftbild', source: background },
  osm: { label: 'OpenStreetMap', source: raster('https://tile.openstreetmap.org/{z}/{x}/{y}.png', 19) },
  // Nur für nichtkommerzielle Seiten: https://openstreetmap.de/germanstyle/
  osm_de: { label: 'OpenStreetMap deutsch', source: raster('https://tile.openstreetmap.de/{z}/{x}/{y}.png', 19) },
  openfreemap: { label: 'OpenFreeMap', style: 'https://tiles.openfreemap.org/styles/bright' },
}

// Verlangt ist das Jahr des Abrufs.
const YEAR = new Date().getFullYear()
const BY = '<a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a>'
const CC = '<a href="https://creativecommons.org/licenses/by/4.0/deed.de">CC BY 4.0</a>'
// Luftbilder der Länder. Neue Region: Name bei ihrem Land ergänzen, sonst zeigt sie nur die graue Karte.
export const AERIALS = [
  {
    regions: ['berlin'],
    url: 'https://gdi.berlin.de/services/wms/truedop_2026',
    layers: 'truedop_2026',
    attribution: 'Luftbild 2026: Geoportal Berlin',
  },
  {
    regions: ['bietigheim_bissingen', 'freiburg', 'karlsruhe', 'metzingen', 'ulm'],
    url: 'https://owsproxy.lgl-bw.de/owsproxy/ows/WMS_LGL-BW_ATKIS_DOP_20_C',
    layers: 'IMAGES_DOP_20_RGB',
    attribution: `Luftbild © <a href="https://www.lgl-bw.de">LGL-BW</a> (${YEAR}), ${BY}`,
  },
  {
    regions: ['neu_ulm'],
    url: 'https://geoservices.bayern.de/od/wms/dop/v1/dop20',
    layers: 'by_dop20c',
    attribution: `Luftbild © <a href="https://www.geodaten.bayern.de">Bayerische Vermessungsverwaltung</a>, ${CC}`,
  },
  {
    regions: ['bremen'],
    url: 'https://geodienste.bremen.de/wms_dop_lb',
    layers: 'dop10_2025_HB,dop10_2025_BHV',
    attribution: `Luftbild 2025 © Landesamt GeoInformation Bremen, ${CC}`,
  },
  {
    regions: ['hamburg'],
    url: 'https://geodienste.hamburg.de/wms_dop_zeitreihe_unbelaubt',
    layers: 'dop_zeitreihe_unbelaubt',
    attribution: `Luftbild © Freie und Hansestadt Hamburg, LGV, ${BY}`,
  },
  {
    regions: ['wiesbaden'],
    url: 'https://www.gds-srv.hessen.de/cgi-bin/lika-services/ogc-free-images.ows',
    // he_dop20_rgb bliebe in kleinen Maßstäben leer.
    layers: 'he_dop_rgb',
    attribution: 'Luftbild © Hessische Verwaltung für Bodenmanagement und Geoinformation',
  },
  {
    regions: ['braunschweig', 'hannover', 'oldenburg'],
    url: 'https://opendata.lgln.niedersachsen.de/doorman/noauth/dop_wms',
    layers: 'ni_dop20',
    attribution: `Luftbild © GeoBasis-DE/LGLN (${YEAR}), ${CC}`,
  },
  {
    regions: ['bonn', 'dortmund', 'hattingen'],
    url: 'https://www.wms.nrw.de/geobasis/wms_nw_dop',
    layers: 'nw_dop_rgb',
    attribution: 'Luftbild © Geobasis NRW',
  },
  {
    regions: ['saarbruecken'],
    url: 'https://geoportal.saarland.de/freewms/truedop',
    layers: 'sl_dop20_rgb',
    attribution: `Luftbild © GeoBasis DE/LVGL-SL, ${BY}`,
  },
  {
    regions: ['magdeburg'],
    url: 'https://www.geodatenportal.sachsen-anhalt.de/wss/service/ST_LVermGeo_DOP_WMS_OpenData/guest',
    layers: 'lsa_lvermgeo_dop20_2',
    attribution: `Luftbild © GeoBasis-DE / LVermGeo LSA, ${BY}`,
  },
  {
    regions: ['kiel', 'luebeck'],
    // Antwortet nur Seiten mit https, lokal bleibt die graue Karte.
    url: 'https://dienste.gdi-sh.de/WMS_SH_DOP20col_OpenGBD',
    layers: 'sh_dop20_rgb',
    attribution: `Luftbild © GeoBasis-DE/LVermGeo SH, ${CC}`,
  },
]

const AERIAL_ZOOM = 13
const HALF = 20037508.342789244
/** Web-Mercator in Metern */
const project = ([lon, lat]) => [
  (lon / 180) * HALF,
  (Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / Math.PI) * HALF,
]

/** Region mit ihrem Dienst, Umriss und Ausdehnung in Metern; ohne passenden Dienst undefined. */
export function aerialOf(name, { type, coordinates }) {
  const service = AERIALS.find(({ regions }) => regions.includes(name))
  if (!service) return undefined
  const rings = (type === 'Polygon' ? [coordinates] : coordinates).flat()
  const lons = rings.flat().map(([lon]) => lon)
  const lats = rings.flat().map(([, lat]) => lat)
  return {
    name,
    service,
    rings: rings.map((ring) => ring.map(project)),
    bounds: [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)],
  }
}

/** Liegt das Rechteck ganz im Umriss? Dann ist keine Ecke des Umrisses darin und seine eigenen sind innen. */
export function covers(rings, [west, south, east, north]) {
  if (rings.some((ring) => ring.some(([x, y]) => x >= west && x <= east && y >= south && y <= north))) return false
  const inside = ([x, y]) => {
    let result = false
    for (const ring of rings) {
      for (let i = 1; i < ring.length; i++) {
        const [[ax, ay], [bx, by]] = [ring[i - 1], ring[i]]
        if (ay > y !== by > y && x < ((bx - ax) * (y - ay)) / (by - ay) + ax) result = !result
      }
    }
    return result
  }
  return [[west, south], [west, north], [east, south], [east, north]].every(inside)
}

const FORMAT = 'FORMAT=image/png'
const tileUrl = ({ url, layers }) =>
  `${url}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=${layers}&STYLES=&${FORMAT}&TRANSPARENT=TRUE` +
  '&CRS=EPSG:3857&WIDTH=512&HEIGHT=512&BBOX={bbox-epsg-3857}'

const aerials = [] // Regionen mit Luftbild, geladen bei der ersten Auswahl

/** PNG ist am Landesrand durchsichtig, aber zehnmal so groß. Ganz in der Region genügt JPEG. */
export function lightAerial(url, regions = aerials) {
  if (!url.includes(FORMAT)) return url
  const tile = url.match(/&BBOX=([^&]+)/)[1].split(',').map(Number)
  const covered = regions.some(({ service, rings }) => url.startsWith(`${service.url}?`) && covers(rings, tile))
  return covered ? url.replace(FORMAT, 'FORMAT=image/jpeg') : url
}

// Weiße Ebene über dem Hintergrund. So wirkt der Regler auf jeden gleich, auch auf fremde Vektorstile.
const VEIL = 'background-veil'

/** Auswahl und Deckkraft (0 bis 100) des Hintergrunds. `before` ist die unterste eigene Ebene. */
export class BackgroundControl {
  constructor({ value, opacity, before, changed }) {
    Object.assign(this, { value, opacity, top: before, before: VEIL, changed })
    this.styles = new Map() // Ebenen je Stil
  }

  onAdd(map) {
    this.map = map
    this.select = element('select', { ariaLabel: 'Hintergrund' })
    for (const [key, { label }] of Object.entries(BACKGROUNDS)) this.select.add(new Option(label, key))
    this.select.value = this.value
    this.select.addEventListener('change', () => {
      this.value = this.select.value
      this.show()
    })
    this.slider = element('input', { type: 'range', min: 0, max: 100, step: 5, value: this.opacity })
    this.slider.addEventListener('input', () => this.fade())
    // Erst beim Loslassen: Browser begrenzen, wie oft sich die Adresse ändern darf.
    this.slider.addEventListener('change', () => this.changed(this.value, this.opacity))
    this.hint = element('p', { role: 'status', hidden: true })
    map.on('move', () => this.showAerials())
    map.once('style.load', () => {
      map.addLayer({ id: VEIL, type: 'background', paint: { 'background-color': '#fff', 'background-opacity-transition': { duration: 0 } } }, this.top)
      this.fade()
      this.show()
    })
    return element(
      'div',
      { className: 'maplibregl-ctrl maplibregl-ctrl-group background' },
      this.select,
      element('label', {}, 'Deckkraft', this.slider),
      this.hint,
    )
  }

  onRemove() {}

  fade() {
    this.opacity = Number(this.slider.value)
    this.slider.ariaValueText = `${this.opacity} %`
    if (this.map.getLayer(VEIL)) this.map.setPaintProperty(VEIL, 'background-opacity', 1 - this.opacity / 100)
  }

  say(text) {
    if (this.hint.textContent !== text) this.hint.textContent = text
    this.hint.hidden = !text
  }

  setVisible(id, visible) {
    const value = visible ? 'visible' : 'none'
    if (this.map.getLayoutProperty(id, 'visibility') !== value) this.map.setLayoutProperty(id, 'visibility', value)
  }

  show() {
    const chosen = BACKGROUNDS[this.value]
    this.say('')
    for (const { source } of new Set(Object.values(BACKGROUNDS))) {
      if (!source) continue
      const id = `background-${source.tiles[0]}`
      if (!this.map.getLayer(id)) {
        if (source !== chosen.source) continue
        this.map.addSource(id, source)
        this.map.addLayer({ id, type: 'raster', source: id }, this.before)
      }
      this.setVisible(id, source === chosen.source)
    }
    for (const [url, ids] of this.styles) for (const id of ids) this.setVisible(id, url === chosen.style)
    if (chosen.style && !this.styles.has(chosen.style)) this.addStyle(chosen.style)
    this.showAerials()
    this.changed(this.value, this.opacity)
  }

  /** Fügt einen fremden Vektorstil unter den eigenen Ebenen ein. */
  async addStyle(url) {
    this.styles.set(url, [])
    try {
      const style = await getJson(url)
      this.map.setGlyphs(style.glyphs)
      this.map.setSprite(style.sprite)
      for (const [name, source] of Object.entries(style.sources)) this.map.addSource(`background-${name}`, source)
      const ids = style.layers
        .filter(({ layout }) => layout?.visibility !== 'none')
        .map((layer) => {
          const id = `background-${layer.id}`
          this.map.addLayer({ ...layer, id, ...(layer.source && { source: `background-${layer.source}` }) }, this.before)
          return id
        })
      this.styles.set(url, ids)
      for (const id of ids) this.setVisible(id, BACKGROUNDS[this.value].style === url)
    } catch (error) {
      console.error(error)
      this.styles.delete(url)
      if (BACKGROUNDS[this.value].style === url) this.say('Der Hintergrund lässt sich nicht laden.')
    }
  }

  /** Alle Regionen mit Luftbild, einmal geladen */
  loadAerials() {
    this.loading ??= getJson(`${items('region')}?limit=1000&properties=name&transform=ST_Simplify,0.0005`)
      .then(({ features }) => {
        const found = features.filter(({ geometry }) => geometry)
          .map(({ geometry, properties: { name } }) => aerialOf(name, geometry))
        aerials.push(...found.filter(Boolean))
        this.loaded = true
        this.showAerials()
      })
      .catch((error) => {
        console.error(error)
        this.loading = undefined
        if (this.value === 'luftbild') this.say('Das Luftbild lässt sich nicht laden.')
      })
  }

  /** Zeigt die Luftbilder der Regionen im Ausschnitt. Andere bleiben aus, sonst stünden alle Quellen in der Karte. */
  showAerials() {
    const active = this.value === 'luftbild'
    if (active && !this.loaded) this.loadAerials()
    if (!this.loaded) return
    const [[west, south], [east, north]] = this.map.getBounds().toArray()
    let any = false
    for (const { name, service, bounds } of aerials) {
      const id = `aerial-${name}`
      const seen = active && bounds[0] < east && bounds[2] > west && bounds[1] < north && bounds[3] > south
      any ||= seen
      if (seen && !this.map.getLayer(id)) {
        this.map.addSource(id, {
          type: 'raster',
          tileSize: 512,
          // Feiner lösen die Bilder nicht auf.
          maxzoom: 19,
          bounds,
          tiles: [tileUrl(service)],
          attribution: service.attribution,
        })
        this.map.addLayer({ id, type: 'raster', source: id, minzoom: AERIAL_ZOOM }, this.before)
      }
      if (this.map.getLayer(id)) this.setVisible(id, seen)
    }
    if (!active) return
    if (!any) this.say('Hier gibt es kein Luftbild.')
    else this.say(this.map.getZoom() < AERIAL_ZOOM ? 'Luftbild erscheint beim Hineinzoomen.' : '')
  }
}
