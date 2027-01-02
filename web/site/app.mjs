import * as maplibregl from './maplibre/maplibre-gl.mjs'
import COLORS from './colors.mjs'
import {
  $, DASHED, GERMAN, LIMITS, MANAGEMENT, RESTRICTIONS, areaSize, asDialog, attribution, base, boundsOf, coverage, dataDates, details, element, extent, getJson, items, number, regionPage, replaceContent, source as origin, swatch, titled, within,
} from './common.mjs'
import { keepBeside, markObject, showSpot, unmarkObject } from './beside.mjs'
import { BACKGROUNDS, BackgroundControl, DEFAULT, lightAerial } from './background.mjs'
import { addDirection, showDirection } from './direction.mjs'
import { borderText, drawing, fromAddress, polygonText, shape, squareMetres, toAddress } from './draw.mjs'
import { MAX_OBJECTS, TYPES, gpx, josmObjects, objectsOf, sendToJosm } from './josm.mjs'
import { links, osmId } from './links.mjs'
import { comparison } from './streets.mjs'
import { lineSide, networkSide } from './sides.mjs'
import { duration, feeTimes, listOf, timesOf } from './times.mjs'

// `other` sammelt alle Werte, die hier nicht einzeln stehen, auch fehlende.
const THEMES = {
  parking_rule: MANAGEMENT,
  position: {
    label: 'Lage',
    values: {
      lane: ['auf der Fahrbahn', COLORS.blue],
      street_side: ['Parkbucht', COLORS.green],
      half_on_kerb: ['halb auf dem Gehweg', COLORS.yellow],
      on_kerb: ['auf dem Gehweg', COLORS.red],
      shoulder: ['auf dem Seitenstreifen', COLORS.purple],
      other: ['andere', DASHED],
    },
    columns: {
      lane: 'capacity_position_lane',
      street_side: 'capacity_position_street_side',
      half_on_kerb: 'capacity_position_half_on_kerb',
      on_kerb: 'capacity_position_on_kerb',
      shoulder: 'capacity_position_shoulder',
      other: 'capacity_position_other',
    },
  },
  orientation: {
    label: 'Ausrichtung',
    values: {
      parallel: ['längs', COLORS.blue],
      diagonal: ['schräg', COLORS.yellow],
      perpendicular: ['quer', COLORS.red],
      other: ['nicht erfasst', DASHED],
    },
    columns: {
      parallel: 'capacity_orientation_parallel',
      diagonal: 'capacity_orientation_diagonal',
      perpendicular: 'capacity_orientation_perpendicular',
      other: 'capacity_orientation_unknown',
    },
  },
}
// Bei Farbfehlsichtigkeit an Helligkeit und Form unterscheidbar, die Form zeigt auch die Legende, siehe swatch()
const LAYERS = {
  segment: { label: 'Parkstreifen', color: COLORS.accent, ids: ['segment_edge', 'segment', 'segment_unknown'], on: true },
  space: { label: 'Einzelne Stellplätze', color: COLORS.space, form: 'dot', ids: ['space'], from: 17 },
  parking_area: { label: 'Parkflächen an der Straße', color: COLORS.parking_area, ids: ['parking_area', 'parking_area_border'] },
  parking_lot: {
    label: 'Parkplätze und Garagen',
    color: COLORS.parking_lot,
    ids: ['parking_lot', 'parking_lot_border', 'parking_lot_point'],
  },
  parking_entrance: { label: 'Einfahrten von Garagen', color: COLORS.parking_entrance, form: 'ring', ids: ['parking_entrance'] },
  no_parking: { label: 'Kein Parken laut OSM', color: COLORS.no_parking, form: 'line', ids: ['no_parking_edge', 'no_parking'] },
  kerb_line: { label: 'Straßenseiten ohne Angaben in OSM', color: COLORS.not_recorded, form: 'dashes', ids: ['kerb_line_edge', 'kerb_line'] },
  cutout: { label: 'Freigehaltene Flächen', ids: ['cutout', 'cutout_edge', 'cutout_border'], from: 15 },
  // Wenige Punkte, die man aus der Ferne finden soll
  tag_issue: { label: 'Hinweise zu OSM-Daten', ids: ['tag_issue'], from: 8 },
}
// Gründe aus api.cutout
const REASONS = {
  junction: ['Kreuzung', COLORS.red],
  driveway: ['Zufahrt', COLORS.blue],
  crossing: ['Querung oder Ampel', COLORS.yellow],
  stop: ['Haltestelle', COLORS.purple],
  turning: ['Wendeplatz', COLORS.pale],
  obstacle: ['Hindernis', COLORS.green],
  parking_area: ['separate Parkfläche', COLORS.dark],
  area_shape: ['Form der Parkfläche', COLORS.pale],
}
// Hinweise aus api.tag_issue, eingefärbt nach Kategorie
const CATEGORIES = {
  missing: ['Vielleicht fehlen Stellplätze', COLORS.red],
  contradictory: ['Angaben passen nicht zusammen', COLORS.yellow],
  incomplete: ['Angabe fehlt oder ist unklar', COLORS.blue],
}
// Je Code: Kategorie, Titel und was zu prüfen ist. Nur offene Fragen und keine fertigen Tags: Sonst trägt sie jemand ein,
// damit der Hinweis verschwindet, obwohl die Ursache eine andere ist.
const ISSUES = {
  area_without_road: ['missing', 'Parkfläche ohne Straße', 'Die Fläche ist als Parken am Straßenrand erfasst, liegt aber an keiner Straße und zählt deshalb nicht mit. Stimmt ihre Lage? Fehlt eine Straße, oder ist es ein Parkplatz abseits davon?'],
  separate_without_area: ['missing', 'Separate Parkfläche fehlt', 'Ist die Parkfläche auf dieser Seite noch nicht erfasst? Oder gibt es hier keine, etwa weil die Angabe für beide Seiten nur auf einer stimmt?'],
  orientation_unusable: ['missing', 'Ausrichtung unklar', 'Ohne Ausrichtung lassen sich die Stellplätze nicht berechnen. Wird längs, schräg oder quer geparkt?'],
  parking_on_lot: ['contradictory', 'Vielleicht doppelt erfasst', 'Der Weg liegt auf einem Parkplatz, dessen Stellplätze schon erfasst sind. Meinen die Parktags am Weg dieselben Plätze, oder gibt es dort weitere?'],
  area_duplicated: ['contradictory', 'Parkfläche doppelt erfasst', 'Hier liegen Parkflächen übereinander. Gezählt wird nur ein Eintrag: die einzelnen Teile, wenn es sie gibt, sonst der jüngste. Meinen sie dieselben Plätze? Dann genügt ein Eintrag. Oder gilt für einen Teil eine eigene Regel? Dann gehört er aus der größeren Fläche ausgespart.'],
  lane_too_narrow: ['contradictory', 'Breite passt nicht zum Parken', 'So käme kaum ein Auto durch, eine der Angaben stimmt also wohl nicht. Ist die Fahrbahn breiter als eingetragen? Oder wird anders geparkt, als es die Parktags beschreiben?'],
  parking_beyond_width: ['contradictory', 'Breite passt nicht zum Parken', 'Ist die Fahrbahn breiter als eingetragen? Oder steht eine Reihe gar nicht auf der Fahrbahn, sondern in einer Parkbucht oder auf dem Gehweg?'],
  area_beyond_width: ['contradictory', 'Parkfläche neben der Fahrbahn', 'Die Fläche soll auf der Fahrbahn liegen, laut Straßenbreite liegt sie daneben. Stimmt die Breite, oder ist es eine Parkbucht? Oder passen Straße und Parkfläche im Luftbild nicht zueinander?'],
  capacity_beyond_length: ['contradictory', 'Anzahl passt nicht zur Länge', 'So viele Autos passen hier nicht hin. Stimmt die Anzahl? Oder wird anders geparkt als eingetragen, etwa quer statt längs?'],
  capacity_differs: ['contradictory', 'Anzahl weicht von der Berechnung ab', 'So eng oder so weit wird kaum geparkt. Gezählt wird die eingetragene Anzahl. Stimmt sie noch? Oder passen Umriss oder Ausrichtung der Fläche nicht?'],
  area_too_shallow: ['contradictory', 'Parkfläche sehr schmal', 'So wie die Fläche eingezeichnet ist, passt kaum ein Auto hinein. Reicht sie in Wirklichkeit weiter? Oder wird anders geparkt als eingetragen, etwa längs statt quer?'],
  area_too_deep: ['contradictory', 'Parkfläche sehr tief fürs Längsparken', 'So tiefe Flächen sind meist zum Quer- oder Schrägparken da, dann passen hier mehr Autos hin als berechnet. Wird quer oder schräg geparkt? Oder stimmt längs, und die Fläche ist zu breit eingezeichnet?'],
  street_name_mismatch: ['contradictory', 'Straßenname passt nicht', 'Name und Lage der Parkfläche widersprechen sich. Ist der Name verwechselt, veraltet oder anders geschrieben als an der Straße? Oder stimmt der Name an der Straße nicht, etwa auf einer Brücke? Oder gehört die Fläche wirklich zur genannten Straße?'],
  side_and_both: ['contradictory', 'Widersprüchliche Parktags', 'Für diese Straßenseite gelten zwei verschiedene Angaben. Gerechnet wird mit der für die einzelne Seite.'],
  capacity_unusable: ['incomplete', 'Kapazität unplausibel', 'Die eingetragene Anzahl ist nicht verwendbar, die Plätze sind geschätzt. Wie viele sind es?'],
  stop_without_side: ['incomplete', 'Haltestelle ohne Straßenseite', 'Ohne Bahnsteig direkt daneben ist nicht erkennbar, auf welcher Seite die Haltestelle liegt. Dort bleibt deshalb nichts frei. Liegen Haltestelle und Bahnsteig an der richtigen Stelle? Oder fehlt hier ein Bahnsteig?'],
  orientation_assumed: ['incomplete', 'Ausrichtung fehlt', 'Gerechnet wird mit einer Annahme, sie kann falsch sein. Bitte nicht übernehmen, sondern nachsehen: Wird hier längs, schräg oder quer geparkt?'],
  car_sharing_without_space: ['incomplete', 'Carsharing ohne Stellplatz', 'In der Nähe der Station ist kein Carsharing-Platz erfasst. Gibt es hier einen?'],
}
const LEGENDS = { cutout: REASONS, tag_issue: CATEGORIES }
const NOTHING = { type: 'FeatureCollection', features: [] }
const MIN_ZOOM = 13
const MIN_COUNT_ZOOM = 14
const LIMIT = 10000

// ---- Ansicht aus der Adresse, siehe writeAddress()

const address = new URLSearchParams(location.search)
// Steht die Position dabei, bleibt sie auch mit gewähltem Gebiet erhalten.
const hasPosition = /[#&]map=/.test(location.hash)
const listed = (key) => (address.get(key) ?? '').split(',').filter(Boolean)
if (address.has('ebenen')) {
  for (const key of Object.keys(LAYERS)) LAYERS[key].on = listed('ebenen').includes(key)
}

// ---- Karte

const source = (name, minzoom = MIN_ZOOM) => ({
  type: 'vector',
  // Darunter wären die Kacheln einer Großstadt unvollständig.
  minzoom,
  maxzoom: 16,
  tiles: [`${base}tiles/api.${name}/{z}/{x}/{y}.pbf`],
  attribution,
})
const layer = (id, type, name, paint, more = {}) => ({
  id,
  type,
  source: name,
  'source-layer': `api.${name}`,
  layout: { visibility: LAYERS[name].on ? 'visible' : 'none' },
  paint,
  ...more,
})
const width = (scale) => ['interpolate', ['exponential', 1.6], ['zoom'], 13, 1.5 * scale, 16, 4 * scale, 20, 18 * scale]

const reasonColor = [
  'match',
  ['get', 'reason'],
  ...Object.entries(REASONS).flatMap(([reason, [, color]]) => [reason, color]),
  COLORS.dark,
]

const issueColor = [
  'match',
  ['get', 'code'],
  ...Object.entries(ISSUES).flatMap(([code, [category]]) => [code, CATEGORIES[category][1]]),
  COLORS.dark,
]

const map = new maplibregl.Map({
  container: 'map',
  hash: 'map',
  locale: GERMAN,
  center: [13.43, 52.483],
  zoom: 15,
  maxZoom: 20,
  transformRequest: (url) => ({ url: lightAerial(url) }),
  style: {
    version: 8,
    sources: {
      segment: source('segment'),
      space: source('space', 16),
      parking_area: source('parking_area'),
      parking_lot: source('parking_lot'),
      parking_entrance: source('parking_entrance'),
      kerb_line: source('kerb_line'),
      cutout: source('cutout', 15),
      tag_issue: source('tag_issue', LAYERS.tag_issue.from),
      // Die Kennung braucht highlight().
      statistics: { ...source('statistics', 8), promoteId: 'id' },
      place: { type: 'geojson', data: NOTHING, attribution },
      street: { type: 'geojson', data: NOTHING, attribution },
      // Angeklickte Stelle, wenn dort mehrere Flächen liegen
      spot: { type: 'geojson', data: NOTHING },
      area: { type: 'geojson', data: NOTHING },
    },
    layers: [
      // In der Übersicht statt der Parkstreifen: Gebiete zum Anklicken.
      {
        id: 'districts',
        type: 'fill',
        source: 'statistics',
        'source-layer': 'api.statistics',
        maxzoom: MIN_ZOOM,
        // Sichtbar ist nur das Gebiet unter dem Mauszeiger: Sie liegen übereinander und würden sich aufschaukeln.
        paint: {
          'fill-color': COLORS.accent,
          'fill-opacity': ['case', ['boolean', ['feature-state', 'hovered'], false], 0.18, 0],
        },
      },
      {
        id: 'district_borders',
        type: 'line',
        source: 'statistics',
        'source-layer': 'api.statistics',
        maxzoom: MIN_ZOOM,
        paint: { 'line-color': COLORS.accent, 'line-width': 1, 'line-opacity': 0.8 },
      },
      layer('parking_lot', 'fill', 'parking_lot', {
        'fill-color': LAYERS.parking_lot.color,
        'fill-opacity': 0.6,
      }, { filter: ['==', ['geometry-type'], 'Polygon'] }),
      // Die Farben der Flächen sind für sich zu hell, erkennbar macht sie der Rand.
      layer('parking_lot_border', 'line', 'parking_lot', { 'line-color': COLORS.parking_lot_border, 'line-width': 1 }, {
        filter: ['==', ['geometry-type'], 'Polygon'],
      }),
      layer('parking_lot_point', 'circle', 'parking_lot', {
        'circle-color': LAYERS.parking_lot.color,
        'circle-radius': 5,
        'circle-stroke-color': COLORS.parking_lot_border,
        'circle-stroke-width': 1,
      }, { filter: ['==', ['geometry-type'], 'Point'] }),
      layer('parking_area', 'fill', 'parking_area', {
        'fill-color': LAYERS.parking_area.color,
        'fill-opacity': 0.7,
      }),
      layer('parking_area_border', 'line', 'parking_area', { 'line-color': COLORS.parking_area_border, 'line-width': 1 }),
      // Heller Rand auf dem Luftbild wie bei den Parkstreifen
      layer('no_parking_edge', 'line', 'kerb_line', { 'line-color': COLORS.white, 'line-width': width(1), 'line-opacity': 0 }, {
        filter: ['==', ['get', 'status'], 'no_parking'],
        layout: { visibility: LAYERS.no_parking.on ? 'visible' : 'none' },
      }),
      layer('no_parking', 'line', 'kerb_line', {
        'line-color': LAYERS.no_parking.color,
        'line-width': width(0.5),
      }, {
        filter: ['==', ['get', 'status'], 'no_parking'],
        layout: { visibility: LAYERS.no_parking.on ? 'visible' : 'none' },
      }),
      layer('kerb_line_edge', 'line', 'kerb_line', { 'line-color': COLORS.white, 'line-width': width(1.1), 'line-opacity': 0 }, {
        filter: ['==', ['get', 'status'], 'unknown'],
      }),
      layer('kerb_line', 'line', 'kerb_line', {
        'line-color': LAYERS.kerb_line.color,
        'line-width': width(0.6),
        'line-dasharray': [2, 1.5],
      }, { filter: ['==', ['get', 'status'], 'unknown'] }),
      layer('cutout', 'fill', 'cutout', { 'fill-color': reasonColor, 'fill-opacity': 0.3 }, { minzoom: LAYERS.cutout.from }),
      layer('cutout_edge', 'line', 'cutout', { 'line-color': COLORS.dark, 'line-width': 3 }, { minzoom: LAYERS.cutout.from }),
      layer('cutout_border', 'line', 'cutout', { 'line-color': reasonColor, 'line-width': 1.5 }, { minzoom: LAYERS.cutout.from }),
      // Die gesuchte Straße als breiter Rand hinter den Parkstreifen
      {
        id: 'street',
        type: 'line',
        source: 'street',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': COLORS.street, 'line-opacity': 0.8, 'line-width': width(2.6) },
      },
      // Rand, damit sich die Streifen vom Hintergrund abheben, siehe showBackground()
      layer('segment_edge', 'line', 'segment', { 'line-color': COLORS.dark, 'line-width': width(1.5) }),
      layer('segment', 'line', 'segment', { 'line-color': COLORS.dark, 'line-width': width(1) }),
      // Helle Striche für die Klasse ohne Angabe, siehe update()
      layer('segment_unknown', 'line', 'segment', { 'line-color': COLORS.white, 'line-width': width(0.35), 'line-dasharray': [4, 4] }),
      layer('space', 'circle', 'space', {
        'circle-color': LAYERS.space.color,
        'circle-radius': 3.5,
        'circle-stroke-color': COLORS.white,
        'circle-stroke-width': 1.5,
      }, { minzoom: LAYERS.space.from }),
      layer('parking_entrance', 'circle', 'parking_entrance', {
        'circle-color': COLORS.white,
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 13, 2, 16, 4],
        'circle-stroke-color': LAYERS.parking_entrance.color,
        'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 13, 2, 16, 3],
      }),
      layer('tag_issue', 'circle', 'tag_issue', {
        'circle-color': issueColor,
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, 2.5, 11, 5, 16, 8],
        'circle-stroke-color': COLORS.white,
        'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 8, 0.5, 11, 1.5, 16, 2],
      }),
      {
        id: 'place',
        type: 'line',
        source: 'place',
        paint: { 'line-color': COLORS.text, 'line-width': 2.5 },
      },
      {
        id: 'area',
        type: 'fill',
        source: 'area',
        filter: ['==', ['geometry-type'], 'Polygon'],
        paint: { 'fill-color': COLORS.text, 'fill-opacity': 0.1 },
      },
      {
        id: 'area_border',
        type: 'line',
        source: 'area',
        filter: ['==', ['geometry-type'], 'LineString'],
        paint: { 'line-color': COLORS.text, 'line-width': 2, 'line-dasharray': [3, 2] },
      },
      {
        id: 'area_corner',
        type: 'circle',
        source: 'area',
        filter: ['==', ['geometry-type'], 'Point'],
        paint: {
          'circle-color': COLORS.white,
          'circle-radius': ['case', ['get', 'middle'], 3, 5.5],
          'circle-stroke-color': COLORS.text,
          'circle-stroke-width': ['case', ['get', 'middle'], 1, 2],
        },
      },
    ],
  },
})
map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }))
map.addControl(new maplibregl.GeolocateControl({
  positionOptions: { enableHighAccuracy: true },
  fitBoundsOptions: { maxZoom: 17 },
  trackUserLocation: true,
}))
map.addControl(new maplibregl.FullscreenControl())
// Unten würde ihn auf dem Handy die Quellenangabe verdecken.
map.addControl(new maplibregl.ScaleControl(), 'top-left')
let chosenBackground = address.get('hintergrund') in BACKGROUNDS ? address.get('hintergrund') : DEFAULT
// Fehlt die Angabe oder ist sie keine Zahl, deckt der Hintergrund ganz.
let opacity = /^\d+$/.test(address.get('deckkraft')) ? Math.min(100, address.get('deckkraft')) : 100
map.addControl(new BackgroundControl({ value: chosenBackground, opacity, before: 'districts', changed: showBackground }), 'top-left')
const loaded = new Promise((resolve) => map.once('style.load', resolve))
loaded.then(() => addDirection(map, 'place'))

const streets = comparison({
  map,
  loaded,
  source: source('street_section'),
  strips: LAYERS.segment.ids,
  isLayerOn: (name) => Boolean(LAYERS[name].on),
  save: () => writeAddress(),
  showPopup: (...values) => showPopup(...values),
  chosen() {
    linked = undefined
    popup?.remove()
    writeAddress()
  },
  shown: () => update(),
  selected: (...values) => select(...values),
})

// ---- Auswahl: Aufteilung, abgewählte Klassen, Gebiet

const hidden = Object.fromEntries(Object.keys(THEMES).map((key) => [key, new Set()]))
const NOTHING_HIDDEN = new Set()
/** Abgewählte Klassen. Sie gelten nur, solange die Karte Parkstreifen zeigt. */
const off = (key) => (streets.isShown() ? NOTHING_HIDDEN : hidden[key])
let place = null // gewähltes Gebiet aus api.statistics
let placeGeometry = null // seine Grenze
const regionNames = new Map() // Region je Kennung in api.statistics
let street = null // gesuchte Straße aus api.street
// Auswahl aus der Adresse, bis sie geladen ist
let wanted = {
  place: address.get('gebiet') ?? undefined,
  street: address.get('strasse') ?? undefined,
  area: fromAddress(address.get('flaeche')) ?? undefined,
}
let selected = null // Objekt im offenen Fenster, wie es in der Adresse steht
// Objekt aus der Adresse, bis es geladen ist
let linked = address.get('objekt') ?? undefined
let area = null // selbst gezeichnete Fläche als Liste von Punkten
let visible = null // Parkstreifen im Ausschnitt oder in der gezeichneten Fläche
let theme = address.get('thema') in THEMES ? address.get('thema') : 'parking_rule'
for (const entry of listed('ohne')) {
  const [key, value] = entry.split('.')
  if (THEMES[key]?.values[value]) hidden[key].add(value)
}

/** Hält Auswahl, Filter und Ebenen in der Adresse fest. Die Position schreibt MapLibre dahinter. */
function writeAddress() {
  if (place || street || area) wanted = {}
  const layers = Object.keys(LAYERS).filter((key) => LAYERS[key].on)
  const without = Object.entries(hidden).flatMap(([key, values]) => [...values].map((value) => `${key}.${value}`))
  const parts = {
    // Was noch lädt oder gescheitert ist, bleibt stehen, damit Neuladen hilft.
    gebiet: place?.id ?? wanted.place,
    strasse: street?.id ?? wanted.street,
    flaeche: area ? toAddress(area) : wanted.area && toAddress(wanted.area),
    objekt: selected ?? linked,
    ansicht: streets.isOn() ? 'strassen' : undefined,
    zahlen: streets.isOn() && streets.hasNumbers() ? 'an' : undefined,
    thema: theme === 'parking_rule' ? undefined : theme,
    ohne: without.length ? without.join(',') : undefined,
    ebenen: layers.join() === 'segment' ? undefined : layers.join(','),
    hintergrund: chosenBackground === DEFAULT ? undefined : chosenBackground,
    deckkraft: opacity === 100 ? undefined : opacity,
  }
  const query = Object.entries(parts)
    .filter(([, value]) => value !== undefined)
    .map(([key, value]) => `${key}=${encodeURIComponent(value).replaceAll('%2F', '/').replaceAll('%2C', ',').replaceAll('%3B', ';')}`)
    .join('&')
  history.replaceState(history.state, '', `${location.pathname}${query && `?${query}`}${location.hash}`)
}

/** Auf hellen Karten brauchen helle Farben einen dunklen Rand, auf dem Luftbild alles einen hellen. */
function showBackground(value, newOpacity) {
  chosenBackground = value
  opacity = newOpacity
  const aerial = value === 'luftbild'
  for (const id of ['no_parking_edge', 'kerb_line_edge']) map.setPaintProperty(id, 'line-opacity', aerial ? 0.9 : 0)
  const isDark = aerial && opacity > 50
  map.setPaintProperty('segment_edge', 'line-color', isDark ? COLORS.white : COLORS.dark)
  streets.onDark(isDark)
  map.setPaintProperty('cutout_edge', 'line-color', isDark ? COLORS.white : COLORS.dark)
  map.setPaintProperty('tag_issue', 'circle-stroke-color', isDark ? COLORS.white : COLORS.dark)
  for (const id of ['place', 'area_border']) map.setPaintProperty(id, 'line-color', isDark ? COLORS.white : COLORS.text)
  writeAddress()
}

const known = (key) => Object.keys(THEMES[key].values).filter((value) => value !== 'other')
const classOf = (key, value) => (known(key).includes(value) ? value : 'other')

/** Filter der API (CQL) für die angekreuzten Klassen, leer ohne Einschränkung. */
function cql() {
  const quoted = (values) => values.map((value) => `'${value}'`).join(',')
  return Object.keys(THEMES)
    .filter((key) => off(key).size)
    .map((key) => {
      const shown = known(key).filter((value) => !off(key).has(value))
      if (off(key).has('other')) return shown.length ? `${key} IN (${quoted(shown)})` : `${key} = ''`
      const without = known(key).filter((value) => off(key).has(value))
      return `(${key} IS NULL OR ${key} NOT IN (${quoted(without)}))`
    })
    .join(' AND ')
}

function mapFilter() {
  // Einzelne Reststücke, auf die kein Fahrzeug passt, sähen sonst aus wie Parkplätze.
  const whole = ['!=', ['get', 'is_remnant'], true]
  const parts = Object.keys(THEMES)
    .filter((key) => off(key).size)
    .map((key) => [
      'match',
      ['coalesce', ['get', key], ''],
      ...known(key).flatMap((value) => [value, !off(key).has(value)]),
      !off(key).has('other'),
    ])
  return ['all', whole, ...parts]
}

/** Gedreht oder gekippt ist das Rechteck der API größer als der sichtbare Ausschnitt. */
const isTurned = () => Boolean(map.getBearing() || map.getPitch())
function isVisible({ geometry }) {
  const { x, y } = map.project(geometry.coordinates)
  const { clientWidth, clientHeight } = map.getCanvas()
  return x >= 0 && y >= 0 && x <= clientWidth && y <= clientHeight
}

const bbox = () => map.getBounds().toArray().flat().map((value) => value.toFixed(5)).join(',')

/** Adresse der Daten, die Karte und Zahlen gerade zeigen */
function requestUrl() {
  const url = new URL(items(place ? 'statistics' : streets.isShown() ? 'street_section' : 'segment'))
  if (place) {
    url.searchParams.set('id', place.id)
  } else {
    if (!area) url.searchParams.set('bbox', bbox())
    url.searchParams.set('limit', LIMIT)
    const filter = [area && `INTERSECTS(geom,${polygonText(area)})`, cql()].filter(Boolean).join(' AND ')
    if (filter) url.searchParams.set('filter', filter)
  }
  return url
}

function showRequest() {
  const url = requestUrl()
  // Erscheint nur, wenn das Kopieren scheitert. Lesbar; der Verweis behält die maskierte Fassung.
  $('request').textContent = decodeURIComponent(url.href.replaceAll('+', ' '))
  $('save').href = url
}

/** Kopiert und meldet das Ergebnis kurz auf dem Knopf. */
async function copy(button, text, onError) {
  const label = (button.dataset.label ??= button.textContent)
  try {
    await navigator.clipboard.writeText(text)
    button.textContent = 'Kopiert'
  } catch {
    button.textContent = onError()
  }
  $('spoken').textContent = button.textContent
  setTimeout(() => (button.textContent = label), 2500)
}
$('copy').addEventListener('click', () =>
  copy($('copy'), requestUrl().href, () => {
    $('request').hidden = false
    getSelection().selectAllChildren($('request'))
    return 'Markiert, bitte selbst kopieren'
  }),
)
function download(text, type, name) {
  const link = element('a', { href: URL.createObjectURL(new Blob([text], { type })), download: name })
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 10000)
}
// Die API nennt keine Quelle, deshalb kommt sie hier in die Datei.
$('save').addEventListener('click', async (event) => {
  event.preventDefault()
  try {
    const { type, ...rest } = await getJson(requestUrl())
    download(JSON.stringify({ type, ...origin, ...rest }), 'application/geo+json', 'parkraum.geojson')
  } catch (error) {
    console.error(error)
    note('Die API antwortet gerade nicht.')
  }
})
$('share').addEventListener('click', () => {
  writeAddress()
  const url = new URL(location.href)
  const { lng, lat } = map.getCenter()
  // Ohne Kartenbewegung fehlt die Position noch in der Adresse.
  if (!/[#&]map=/.test(url.hash)) url.hash = `map=${map.getZoom().toFixed(2)}/${lat.toFixed(5)}/${lng.toFixed(5)}`
  copy($('share'), url.href, () => 'Bitte aus der Adresszeile kopieren')
})

/**
 * Merkt sich das Objekt im Fenster `opened` für die Adresse: Ebene, Kennung und angeklickte Stelle. Freigehaltene
 * Flächen haben keine Kennung, bei Stellplätzen ist es die des Parkstreifens. Dort entscheidet die Stelle.
 */
function select(source, p, lngLat, opened) {
  const key = { tag_issue: `${p.osm_type}${p.osm_id}`, space: p.segment_id, cutout: '' }[source] ?? p.id
  const own = [source, key, lngLat.toArray().map((value) => value.toFixed(6)).join()].join('/')
  selected = own
  linked = undefined
  writeAddress()
  opened.on('close', () => {
    if (selected !== own) return
    selected = null
    writeAddress()
  })
}

// ---- Zahlen

/** Geladene Parkstreifen, deren Klassen alle angekreuzt sind. `except` bleibt dabei außer Acht. */
const chosenRows = (except) =>
  visible.filter((row) => Object.keys(THEMES).every((key) => key === except || !off(key).has(classOf(key, row[key]))))

/** Zeitweise eingeschränkte Stellplätze nach derselben Regel wie in api.statistics, null solange nichts gezählt ist. */
function countTemporary() {
  if (place) return place.capacity_restricted_temporary
  return visible && chosenRows().filter(isTemporary).reduce((sum, row) => sum + (row.capacity ?? 0), 0)
}

/** Stellplätze je Klasse, null solange nichts gezählt ist. */
function counts() {
  const { values, columns } = THEMES[theme]
  if (place) {
    return Object.fromEntries(Object.keys(values).map((key) => [key, place[columns[key]] ?? 0]))
  }
  if (!visible) return null
  const sums = Object.fromEntries(Object.keys(values).map((key) => [key, 0]))
  for (const row of chosenRows(theme)) sums[classOf(theme, row[theme])] += row.capacity ?? 0
  return sums
}

/** Worauf sich die Zahlen beziehen. */
const countedWhere = () =>
  place ? `in ${place.name}` : area ? 'in der gezeichneten Fläche' : 'im Kartenausschnitt'

/** Meldung unter der Zahl. Unverändert nicht neu setzen, sonst lesen Screenreader sie bei jeder Bewegung der Karte vor. */
function note(text) {
  if ($('note').textContent !== text) $('note').textContent = text
}

function showNumbers() {
  const sums = counts()
  const { values } = THEMES[theme]
  const shown = sums && Object.keys(values).filter((key) => place || !off(theme).has(key))
  $('total-title').textContent = `Stellplätze ${countedWhere()}`
  if (place) {
    $('total').textContent = number(place.capacity)
    note(
      place.is_comparable === false
        ? `Nur ${coverage(place.coverage_percent)} der Straßenseiten sind erfasst, insgesamt gibt es mehr Stellplätze.`
        : `Am Straßenrand, ${coverage(place.coverage_percent)} der Straßenseiten sind erfasst.`,
    )
  } else {
    $('total').textContent = sums ? number(shown.reduce((sum, key) => sum + sums[key], 0)) : '–'
  }
  const all = sums ? Object.values(sums).reduce((sum, value) => sum + value, 0) : 0
  $('classes').replaceChildren(
    ...Object.entries(values).map(([key, [label, color]]) => {
      const isOff = hidden[theme].has(key)
      const box = element('input', { type: 'checkbox', checked: !isOff })
      box.addEventListener('change', () => {
        hidden[theme][box.checked ? 'delete' : 'add'](key)
        update()
        $('classes').querySelectorAll('input')[Object.keys(values).indexOf(key)].focus()
      })
      const bar = element('i', { className: 'bar' })
      bar.style.setProperty('--color', color)
      bar.style.setProperty('--share', all ? `${(100 * sums[key]) / all}%` : '0')
      const value = element('b', { textContent: sums ? number(sums[key]) : '' })
      const row = element('label', { className: isOff ? 'off' : '' }, box, swatch(color), label, value, ...(sums ? [bar] : []))
      if (all) row.title = `${number((100 * sums[key]) / all, 1)} %`
      return element('li', {}, row)
    }),
  )
  const temporary = countTemporary()
  const facts = temporary === null ? [] : [['davon zeitweise eingeschränkt', number(temporary)]]
  if (place) {
    facts.push(
      ['ganz oder halb auf dem Gehweg', number(place.capacity_on_kerb)],
      ['Platzbedarf, berechnet', areaSize(place.capacity_area_m2)],
    )
  } else if (area) {
    facts.push(['Größe der Fläche', areaSize(squareMetres(area))])
  }
  $('facts').replaceChildren(
    ...facts.flatMap(([name, value]) => [element('dt', { textContent: name }), element('dd', { textContent: value })]),
  )
  const region = place && regionNames.get(place.id)
  $('region-link').hidden = !region
  if (region) $('region-link').firstElementChild.href = regionPage(region)
}

const COUNTED = ['id', 'capacity', 'restrictions', 'restrictions_temporary', ...Object.keys(THEMES)].join(',')

/** Zählt in der gezeichneten Fläche. Von Parkstreifen am Rand zählen nur die Stellplätze innerhalb. */
async function countArea() {
  running?.abort()
  running = new AbortController()
  const { signal } = running
  const inside = `INTERSECTS(geom,${polygonText(area)})`
  const load = async (name, filter, properties) => {
    const url = new URL(items(name))
    url.search = new URLSearchParams({ filter, properties, limit: LIMIT, transform: 'ST_Centroid' })
    const { features } = await getJson(url, { signal })
    return features.map((feature) => feature.properties)
  }
  visible = null
  note('Wird gezählt …')
  showNumbers()
  try {
    const [found, border] = await Promise.all([
      load('segment', inside, COUNTED),
      load('segment', `INTERSECTS(geom,${borderText(area)})`, 'id'),
    ])
    if (found.length >= LIMIT) {
      note('Zu viele Parkstreifen auf einmal, bitte eine kleinere Fläche zeichnen.')
      return
    }
    const cut = new Map(border.map(({ id }) => [id, 0]))
    const ids = [...cut.keys()]
    const parts = []
    for (let start = 0; start < ids.length; start += 50) parts.push(ids.slice(start, start + 50))
    const spaces = await Promise.all(
      parts.map((part) => load('space', `segment_id IN (${part.join(',')}) AND ${inside}`, 'segment_id')),
    )
    for (const { segment_id: id } of spaces.flat()) cut.set(id, cut.get(id) + 1)
    visible = found.map((row) => (cut.has(row.id) ? { ...row, capacity: cut.get(row.id) } : row))
    note('Am Straßenrand, soweit in OpenStreetMap erfasst.')
  } catch (error) {
    if (signal.aborted) return
    console.error(error)
    note('Die API antwortet gerade nicht.')
  }
  showNumbers()
}

let running
async function countVisible() {
  // Diese Zahlen hängen nicht vom Ausschnitt ab.
  if (area) return
  running?.abort()
  if (place) return
  if (map.getZoom() < MIN_COUNT_ZOOM) {
    visible = null
    note('Zum Zählen näher heranzoomen oder ein Gebiet auf der Karte anklicken.')
    return showNumbers()
  }
  running = new AbortController()
  const { signal } = running
  const url = new URL(items('segment'))
  url.search = new URLSearchParams({
    bbox: bbox(),
    limit: LIMIT,
    properties: COUNTED,
    transform: 'ST_Centroid',
  })
  try {
    const { features } = await getJson(url, { signal })
    if (features.length >= LIMIT) {
      visible = null
      note('Zu viele Parkstreifen auf einmal, bitte näher heranzoomen.')
    } else {
      const turned = isTurned()
      const inside = turned ? features.filter(isVisible) : features
      visible = inside.map((feature) => feature.properties)
      note('Am Straßenrand, soweit in OpenStreetMap erfasst.')
    }
  } catch (error) {
    if (signal.aborted) return
    console.error(error)
    visible = null
    note('Die API antwortet gerade nicht.')
  }
  showNumbers()
}

// Anzahl der Hinweise in der Legende, je Kategorie und zusammen
const issueCounts = Object.fromEntries(Object.keys(CATEGORIES).map((category) => [category, element('b', { textContent: '–' })]))
const issueTotal = element('b', { textContent: '–' })
const issueWhere = element('span')
let allIssues
let countedIssues = [] // was gerade gezählt ist, zum Mitnehmen
/** Zählt die Hinweise in der Auswahl, ohne Auswahl im Ausschnitt. Geladen werden sie einmal alle, wenn die Ebene an ist. */
async function countIssues() {
  issueWhere.textContent = countedWhere()
  if (!LAYERS.tag_issue.on) return
  const url = new URL(items('tag_issue'))
  url.search = new URLSearchParams({ limit: LIMIT })
  allIssues ??= getJson(url)
  try {
    const { features } = await allIssues
    // Erst nach dem Laden lesen, die Auswahl kann inzwischen eine andere sein.
    const chosen = place ? placeGeometry : area && { type: 'Polygon', coordinates: [area] }
    const isInside = chosen ? within(chosen) : isVisible
    const found = features.filter(isInside)
    const inside = found.map(({ properties }) => ISSUES[properties.code]?.[0])
    // An der Grenze der API fehlen Hinweise, dann stimmt keine Zahl.
    const isComplete = features.length < LIMIT
    for (const [category, node] of Object.entries(issueCounts)) {
      node.textContent = isComplete ? number(inside.filter((value) => value === category).length) : '–'
    }
    issueTotal.textContent = isComplete
      ? `${number(inside.length)} von ${number(features.length)}`
      : `insgesamt über ${number(LIMIT)}`
    countedIssues = isComplete ? found : []
    showTakeaway()
  } catch (error) {
    allIssues = undefined
    countedIssues = []
    showTakeaway()
    console.error(error)
  }
}

// ---- Hinweise mitnehmen: nach JOSM oder als GPX

const issueKind = element('select')
const issueJosm = element('button', { type: 'button', textContent: 'In JOSM laden' })
const issueGpx = element('button', { type: 'button', textContent: 'Als GPX laden' })
const issueNote = element('p', { className: 'muted', role: 'status' })
const takeaway = element(
  'div',
  { className: 'takeaway' },
  element('label', { className: 'field' }, 'Abarbeiten', issueKind),
  element('p', { className: 'links' }, issueJosm, issueGpx),
  issueNote,
)
// Zwei Codes können denselben Titel haben, zur Wahl steht er nur einmal.
issueKind.append(
  new Option('alle Hinweise', ''),
  ...Object.entries(CATEGORIES).map(([category, [label]]) => {
    const titles = new Set(Object.values(ISSUES).filter(([key]) => key === category).map(([, title]) => title))
    return element('optgroup', { label }, ...[...titles].map((title) => new Option(title, title)))
  }),
)
const takenIssues = (title = issueKind.value) =>
  title ? countedIssues.filter(({ properties }) => ISSUES[properties.code]?.[1] === title) : countedIssues

function showTakeaway() {
  for (const option of issueKind.options) {
    option.dataset.label ??= option.textContent
    option.textContent = `${option.dataset.label} (${number(takenIssues(option.value).length)})`
  }
  issueJosm.disabled = issueGpx.disabled = !takenIssues().length
  issueNote.textContent = ''
}
issueKind.addEventListener('change', showTakeaway)
showTakeaway()

issueJosm.addEventListener('click', async () => {
  const objects = objectsOf(takenIssues())
  if (objects.length > MAX_OBJECTS) {
    issueNote.textContent = `JOSM bekommt höchstens ${number(MAX_OBJECTS)} Objekte auf einmal, hier sind es ${number(objects.length)}. Bitte ein kleineres Gebiet oder eine Art wählen.`
    return
  }
  issueNote.textContent = 'JOSM lädt …'
  issueNote.textContent = (await sendToJosm(josmObjects(objects)))
    ?? `${number(objects.length)} ${objects.length === 1 ? 'Objekt' : 'Objekte'} an JOSM übergeben, ohne Umgebung. Die Befunde dazu stehen in der GPX-Datei.`
})
issueGpx.addEventListener('click', () => {
  const describe = ({ code }) => ({ title: ISSUES[code]?.[1] ?? 'Hinweis', advice: ISSUES[code]?.[2] })
  download(gpx(takenIssues(), describe), 'application/gpx+xml', 'parkraum-hinweise.gpx')
})

function update() {
  loaded.then(() => {
    const { values } = THEMES[theme]
    const stops = known(theme).flatMap((value) => [value, values[value][1]])
    map.setPaintProperty('segment', 'line-color', ['match', ['coalesce', ['get', theme], ''], ...stops, COLORS.dark])
    for (const id of LAYERS.segment.ids) map.setFilter(id, mapFilter())
    const unknown = ['!', ['in', ['coalesce', ['get', theme], ''], ['literal', known(theme)]]]
    map.setFilter('segment_unknown', [...mapFilter(), unknown])
  })
  showNumbers()
  countIssues()
  showRequest()
  writeAddress()
}

// ---- Eigene Fläche

let popup
/** Fenster auf der Karte. Es nimmt den Fokus und gibt ihn beim Schließen an die Karte zurück. */
function showPopup(lngLat, content, options = { maxWidth: '22rem', className: 'panel' }) {
  popup?.remove()
  popup = new maplibregl.Popup({ ...options, focusAfterOpen: false }).setLngLat(lngLat).setDOMContent(content).addTo(map)
  content.focus({ preventScroll: true })
  popup.on('close', () => {
    if (document.activeElement === document.body) map.getCanvas().focus({ preventScroll: true })
  })
  return popup
}

const pen = drawing(map, {
  show: (points, editable) => map.getSource('area').setData(shape(points, editable)),
  finished: (points) => chooseArea(points, false),
  corner(point, move, remove) {
    const choice = (textContent, choose) => {
      const button = element('button', { type: 'button', textContent })
      button.addEventListener('click', () => {
        opened.remove()
        choose()
      })
      return button
    }
    const buttons = [choice('Eckpunkt verschieben', move), ...(remove ? [choice('Eckpunkt entfernen', remove)] : [])]
    const opened = showPopup(point, asDialog(element('div', { className: 'corner' }, ...buttons), 'Eckpunkt'), { offset: 8 })
  },
  hint: (text) => ($('draw-hint').textContent = text),
})

function showPen() {
  const focused = document.activeElement
  $('draw').hidden = pen.active
  $('draw').textContent = area ? 'Neu zeichnen' : 'Stellplätze in eigener Fläche zählen'
  $('draw-finish').hidden = $('draw-undo').hidden = !pen.active
  $('draw-hint').hidden = !pen.active && !area
  $('draw-remove').hidden = !pen.active && !area
  $('draw-remove').textContent = pen.active ? 'Abbrechen' : 'Fläche entfernen'
  // Verschwindet der gerade gedrückte Knopf, stünde die Tastatur sonst wieder am Anfang der Seite.
  if (['draw', 'draw-finish', 'draw-undo', 'draw-remove'].includes(focused?.id) && focused.hidden)
    $(pen.active ? 'draw-finish' : 'draw').focus({ preventScroll: true })
}

function dropArea() {
  popup?.remove()
  streets.drop()
  pen.stop()
  area = null
  showPen()
  loaded.then(() => map.getSource('area').setData(NOTHING))
}

/** Hebt jede Auswahl auf, danach zählt wieder der Ausschnitt. */
async function clearChoice() {
  place = street = null
  $('place').value = ''
  $('clear').hidden = true
  dropArea()
  update()
  await loaded
  map.getSource('place').setData(NOTHING)
  map.getSource('street').setData(NOTHING)
}

async function chooseArea(points, move) {
  await clearChoice()
  area = points
  pen.edit(points)
  showPen()
  update()
  if (move) map.fitBounds(extent(points), FIT)
  await countArea()
}

$('draw').addEventListener('click', async () => {
  linked = undefined
  await clearChoice()
  pen.start()
  showPen()
  // Dort geht es weiter: Enter setzt Eckpunkte, siehe Fadenkreuz.
  map.getCanvas().focus({ preventScroll: true })
  countVisible()
  // Auf dem Handy steht die Karte über den Knöpfen.
  map.getContainer().scrollIntoView({ block: 'nearest', behavior: 'smooth' })
})
$('draw-finish').addEventListener('click', () => pen.finish())
$('draw-undo').addEventListener('click', () => pen.undo())
$('draw-remove').addEventListener('click', () => {
  dropArea()
  update()
  countVisible()
})
addEventListener('keydown', ({ key }) => {
  if (key !== 'Escape') return
  if (popup?.isOpen()) popup.remove()
  else if (!pen.release() && pen.active) $('draw-remove').click()
})

for (const [key, { label }] of Object.entries(THEMES)) $('theme').add(new Option(label, key))
$('theme').value = theme
$('theme').addEventListener('change', () => {
  theme = $('theme').value
  update()
})

let timer
map.on('moveend', () => {
  showRequest()
  clearTimeout(timer)
  timer = setTimeout(() => {
    countVisible()
    // In einer Auswahl hängt die Zahl nicht vom Ausschnitt ab.
    if (!place && !area) countIssues()
  }, 300)
})

// ---- Ebenen

// Aus einem Link können andere Ebenen kommen, dann soll man sie sehen.
$('layer-choice').open = Object.entries(LAYERS).some(([key, { on }]) => Boolean(on) !== (key === 'segment'))
$('layers').append(
  ...Object.entries(LAYERS).map(([key, { label, color, form, ids, on, from }]) => {
    const box = element('input', { type: 'checkbox', checked: Boolean(on) })
    box.addEventListener('change', async () => {
      LAYERS[key].on = box.checked
      writeAddress()
      if (key === 'tag_issue') countIssues()
      streets.layersChanged()
      await loaded
      for (const id of ids) map.setLayoutProperty(id, 'visibility', box.checked ? 'visible' : 'none')
      if (box.checked && from && map.getZoom() < from) map.easeTo({ zoom: from + 0.5 })
    })
    // Parkstreifen und Ebenen mit Legende haben mehrere Farben.
    const row = element('label', {}, box, ...(key === 'segment' || !color ? [] : [swatch(color, form)]), label)
    row.append(element('small', { textContent: `ab ZL ${from ?? MIN_ZOOM}`, title: 'Zoomstufe, ab der die Ebene erscheint' }))
    if (!LEGENDS[key]) return element('li', {}, row)
    const legend = element(
      'ul',
      { className: 'legend' },
      ...Object.entries(LEGENDS[key]).map(([value, [name, shade]]) =>
        element('li', {}, swatch(shade, key === 'tag_issue' ? 'dot' : ''), name, ...(key === 'tag_issue' ? [issueCounts[value]] : [])),
      ),
      ...(key === 'tag_issue' ? [element('li', {}, issueWhere, issueTotal)] : []),
    )
    return element('li', {}, row, legend, ...(key === 'tag_issue' ? [takeaway] : []))
  }),
)

// ---- Suche nach Gebieten und Straßen

const places = [] // { id, name, detail, key }
// Schreibweise wie core.search_key in der Datenbank
const searchKey = (text) =>
  text
    .toLowerCase()
    .replaceAll('ß', 'ss')
    .replaceAll('ä', 'ae')
    .replaceAll('ö', 'oe')
    .replaceAll('ü', 'ue')
    .replaceAll('strasse', 'str')
    .replace(/[^\p{L}\p{N}]/gu, '')

async function loadPlaces() {
  const url = new URL(items('statistics'))
  url.search = new URLSearchParams({
    limit: LIMIT,
    properties: 'id,name,admin_level,regions,relation_id,osm_timestamp,calculated_at',
    transform: 'ST_PointOnSurface',
  })
  const { features } = await getJson(url)
  const rows = features.map((feature) => feature.properties)
  // Alle Zeilen entstehen im selben Lauf.
  $('dates').textContent = dataDates(rows[0])
  $('dates').hidden = !$('dates').textContent
  // Eine Region aus einer Verwaltungsgrenze steht doppelt da, die Grenze hat den besseren Namen.
  const covered = new Set(rows.filter((row) => row.admin_level).flatMap((row) => row.regions))
  for (const { id, name, admin_level: level, regions } of rows) {
    if (!level && covered.has(name)) continue
    const detail = level ? `Ebene ${level} in ${regions.map(titled).join(', ')}` : 'Region'
    places.push({ id, name, detail, key: searchKey(name), level: Number(level ?? 0) })
  }
  places.sort((a, b) => a.level - b.level || a.name.localeCompare(b.name, 'de'))
}

/** Eine Region kann als sie selbst oder als ihre Verwaltungsgrenze gewählt sein. */
async function loadRegionNames() {
  const { features } = await getJson(`${items('region')}?limit=1000&properties=name,source&transform=ST_PointOnSurface`)
  for (const { properties: { name, source } } of features) {
    regionNames.set(`region/${name}`, name)
    if (source.startsWith('relation ')) regionNames.set(source.replace('relation ', 'relation/'), name)
  }
  if (place) showNumbers()
}

const FIT = { padding: 30, animate: false, maxZoom: 17 }

async function choosePlace(id, move = true) {
  const { features } = await getJson(`${items('statistics')}?id=${encodeURIComponent(id)}`)
  if (!features.length) return
  street = null
  place = features[0].properties
  placeGeometry = features[0].geometry
  dropArea()
  $('place').value = place.name
  $('clear').hidden = false
  update()
  await loaded
  map.getSource('street').setData(NOTHING)
  map.getSource('place').setData(features[0])
  if (move) map.fitBounds(boundsOf(features[0].geometry), FIT)
}

async function chooseStreet(id, move = true) {
  const { features } = await getJson(`${items('street')}?id=${encodeURIComponent(id)}`)
  if (!features.length) return
  const [{ geometry, properties }] = features
  place = null
  street = properties
  dropArea()
  $('place').value = `${street.name}, ${street.place}`
  $('clear').hidden = false
  update()
  await loaded
  map.getSource('place').setData(NOTHING)
  map.getSource('street').setData(geometry)
  if (move) map.fitBounds(extent(geometry.coordinates.flat()), FIT)
  countVisible()
}

$('clear').addEventListener('click', async () => {
  // Der Knopf verschwindet gleich, siehe showPen()
  $('share').focus({ preventScroll: true })
  linked = undefined
  await clearChoice()
  countVisible()
})

let hits = []
let active = -1
function showHits(message) {
  active = -1
  $('place').removeAttribute('aria-activedescendant')
  $('hits').replaceChildren(
    ...hits.map(({ name, detail, choose }, index) => {
      const hit = element('li', { id: `hit-${index}`, role: 'option', ariaSelected: 'false' }, name, element('small', { textContent: detail }))
      // Vor dem Verlassen des Felds, das die Liste schließt
      hit.addEventListener('mousedown', (event) => event.preventDefault())
      hit.addEventListener('click', () => take(choose))
      return hit
    }),
    ...(message ? [element('li', { className: 'muted', ariaHidden: 'true', textContent: message })] : []),
  )
  $('spoken').textContent = message ?? (hits.length ? `${hits.length} Treffer` : '')
  const open = Boolean(hits.length || message)
  $('hits').hidden = !open
  $('place').ariaExpanded = String(open)
}
function closeHits() {
  searching?.abort()
  clearTimeout(typing)
  hits = []
  showHits()
}
function take(choose) {
  linked = undefined
  closeHits()
  choose().catch((error) => {
    console.error(error)
    showHits('Die API antwortet gerade nicht.')
  })
}
function mark(index) {
  active = (index + hits.length) % hits.length
  ;[...$('hits').children].forEach((node, position) => (node.ariaSelected = String(position === active)))
  $('hits').children[active].scrollIntoView({ block: 'nearest' })
  $('place').setAttribute('aria-activedescendant', `hit-${active}`)
}

let searching
let typing
async function search() {
  const text = $('place').value.trim()
  searching?.abort()
  if (searchKey(text).length < 2) {
    hits = []
    return showHits()
  }
  searching = new AbortController()
  const { signal } = searching
  const key = searchKey(text)
  const found = places
    .filter((entry) => entry.key.includes(key))
    .sort((a, b) => b.key.startsWith(key) - a.key.startsWith(key))
    .slice(0, 5)
    .map(({ id, name, detail }) => ({ name, detail, choose: () => choosePlace(id) }))
  hits = found
  showHits('Straßen werden gesucht …')
  try {
    const url = `${base}api/functions/api.search_street/items.json?${new URLSearchParams({ query: text, limit: 20 })}`
    const { features } = await getJson(url, { signal })
    const streets = (features ?? []).map(({ properties: { id, name, place: area, regions } }) => {
      const towns = regions.map(titled).filter((town) => town !== area)
      return { name, detail: [area, ...towns].join(', '), choose: () => chooseStreet(id) }
    })
    hits = [...found, ...streets]
    showHits(hits.length ? undefined : 'Nichts gefunden. Gesucht wird nur in den importierten Regionen, ohne Hausnummern.')
  } catch (error) {
    if (signal.aborted) return
    console.error(error)
    showHits('Die Straßensuche antwortet gerade nicht.')
  }
}
$('place').addEventListener('input', () => {
  clearTimeout(typing)
  typing = setTimeout(search, 250)
})
$('place').addEventListener('focus', () => $('place').select())
$('place').addEventListener('blur', closeHits)
$('place').addEventListener('keydown', (event) => {
  if (event.key === 'Escape') return closeHits()
  if (!hits.length) return
  if (event.key === 'ArrowDown') mark(active + 1)
  else if (event.key === 'ArrowUp') mark(active < 0 ? hits.length - 1 : active - 1)
  else if (event.key === 'Enter') take(hits[Math.max(active, 0)].choose)
  else return
  event.preventDefault()
})

// ---- Auskunft beim Klick

const LOTS = {
  surface: 'Parkplatz',
  garage: 'Garage',
  carport: 'Carport',
  multi_storey: 'Parkhaus',
  underground: 'Tiefgarage',
  rooftop: 'Parkdeck auf dem Dach',
  space: 'Einzelner Stellplatz',
}
const POSITIONS = { yes: 'nicht genauer erfasst' }
const isTemporary = (p) => !listOf(p.restrictions).length && listOf(p.restrictions_temporary).length > 0
const limits = (names) => [...new Set(names.map((name) => LIMITS[name] ?? name))]
const KINDS = {
  bus: 'Bus',
  tram: 'Straßenbahn',
  sign: 'Haltestellenschild',
  turning_circle: 'Wendekreis',
  notch: 'Einschnitt',
  pointed_end: 'spitzes Ende',
  turning_loop: 'Wendeschleife',
  default: 'andere',
  tree: 'Baum',
  street_lamp: 'Straßenlaterne',
  street_cabinet: 'Schaltkasten',
  bollard: 'Poller',
  collision_protection: 'Rammschutz',
  barrier_board: 'Absperrung',
  traffic_sign: 'Verkehrszeichen',
  advertising: 'Werbung',
  recycling: 'Wertstoffcontainer',
  parklet: 'Parklet',
  two_wheeler: 'Abstellplatz für Zweiräder',
  small_electric_vehicle_parking: 'Abstellplatz für E-Scooter',
  mobility_hub: 'Mobilitätsstation',
  loading_ramp: 'Laderampe',
}
const ACCESS = { public: 'öffentlich', customers: 'nur für Kunden', private: 'privat', other: 'eingeschränkt' }
const named = (key, value) => THEMES[key].values[classOf(key, value)][0]
const missing = (value) => value === undefined || value === null
const SOURCES = { estimated: 'berechnet', spaces: 'gezählt', tag_estimated: 'OSM, geschätzt' }
const rows = {
  capacity: ({ capacity, capacity_source: from }) => [
    'Stellplätze',
    missing(capacity) ? 'unbekannt' : `${number(capacity)} (${SOURCES[from] ?? 'OSM'})`,
  ],
  management: (p) => [
    'Bewirtschaftung',
    // „Kostenlos“ wäre bei einem reservierten oder zeitweise gesperrten Platz missverständlich.
    p.management === 'free' && (listOf(p.restrictions).length || listOf(p.restrictions_temporary).some((name) => name !== 'time_limited')) ? 'ohne Parkgebühr' : named('parking_rule', p.management),
  ],
  // Die Höchstparkdauer hat eine eigene Zeile.
  restrictions: (p) => ['Einschränkung', limits(listOf(p.restrictions).filter((name) => name !== 'time_limited' || !p.maxstay))],
  fee: (p) => ['Gebührenzeit', feeTimes(p)],
  temporary: (p) => ['Zeitweise', timesOf(p).map(({ name, times }) =>
    element('div', { className: 'rule' }, ...[name, ...times].map((textContent) => element('div', { textContent }))))],
  position: (p) => ['Lage', POSITIONS[p.position] ?? named('position', p.position)],
  orientation: (p) => ['Ausrichtung', named('orientation', p.orientation)],
  zone: (p) => ['Parkzone', p.zone],
  maxstay: (p) => ['Höchstparkdauer', duration(p.maxstay)],
  length: (p) => ['Länge', `${number(p.length_m)} m`],
  side: (p) => ['Straßenseite', p.sideName],
  // Wie im Tag, sonst fände man beim Bearbeiten die falsche Seite. Die Pfeile zeichnet showDirection().
  drawn: (p) => ['Seite in OSM', p.side && `${p.side === 'left' ? 'links' : 'rechts'} in Pfeilrichtung`],
}
const pick = (p, ...names) => names.map((name) => rows[name](p))
const DETAILS = {
  segment: (p) => [
    p.name ?? 'Straße ohne Namen',
    pick(p, 'capacity', 'management', 'fee', 'restrictions', 'temporary', 'zone', 'maxstay', 'position', 'orientation', 'length', 'side', 'drawn'),
  ],
  // Die Regeln stehen nur am Parkstreifen.
  space: (p, segment) => [
    segment ? `Stellplatz, ${segment.name ?? 'Straße ohne Namen'}` : 'Stellplatz',
    [
      ...(segment ? pick(segment, 'management', 'fee', 'restrictions', 'temporary', 'zone', 'maxstay') : []),
      ...pick(p, 'position', 'orientation', 'side', 'drawn'),
    ],
  ],
  parking_area: (p) => [
    'Parkfläche an der Straße',
    pick(p, 'capacity', 'management', 'fee', 'restrictions', 'temporary', 'zone', 'maxstay', 'position', 'orientation'),
  ],
  parking_lot: (p) => [
    p.name ?? LOTS[p.kind] ?? 'Parkplatz',
    [['Art', p.name && (LOTS[p.kind] ?? p.kind)], ...pick(p, 'capacity', 'management', 'fee', 'restrictions', 'temporary', 'zone', 'maxstay')],
  ],
  parking_entrance: (p, lot) => [
    LOTS[p.kind] ? `Einfahrt: ${LOTS[p.kind]}` : 'Einfahrt',
    [
      // Zählt nirgends mit: Mehrere Einfahrten können zur selben Garage gehören.
      lot
        ? rows.capacity(lot)
        : ['Stellplätze', missing(p.capacity_tagged) ? 'nicht erfasst' : `${number(p.capacity_tagged)} (OSM, nicht mitgezählt)`],
      ['Garage', lot && 'als Fläche eingezeichnet'],
      ['Zugang', missing(p.access) ? 'nicht erfasst' : ACCESS[p.access_type]],
    ],
  ],
  kerb_line: (p) => [
    p.name ?? 'Straße ohne Namen',
    [
      ['Parken', p.status === 'no_parking' ? 'nein' : 'nicht erfasst'],
      ['Verbot', RESTRICTIONS[p.restriction] ?? p.restriction],
      ...pick(p, 'length', 'side', 'drawn'),
    ],
  ],
}

// Die eingezeichnete Garage, an deren Rand oder in der eine Einfahrt liegt
async function lotOf({ properties: { kind }, geometry: { coordinates: [x, y] } }) {
  // Ein Meter Spielraum, weil Kacheln die Lage runden
  const dy = 1 / 111320
  const dx = dy / Math.cos((y * Math.PI) / 180)
  const { features } = await getJson(`${items('parking_lot')}?bbox=${[x - dx, y - dy, x + dx, y + dy]}`)
  return (features ?? [])
    .map(({ properties }) => properties)
    .filter((lot) => ['underground', 'multi_storey', 'rooftop'].includes(lot.kind) && (!kind || lot.kind === kind))
    .sort((a, b) => a.id - b.id)[0]
}

const ISSUE_KEYS = ['osm_type', 'osm_id', 'side', 'code']
/** Ein Hinweis aus api.tag_issue. Er kann falsch sein, deshalb die Bitte um Prüfung. */
function issue({ properties, geometry }) {
  const { osm_type: type, osm_id: id, side, code, detail } = properties
  const [, title, advice] = ISSUES[code] ?? [, 'Hinweis']
  const object = `${TYPES[type]}/${id}`
  return details(
    title,
    [
      ['Befund', detail],
      rows.drawn({ side }),
      osmId(object),
    ],
    ...(advice ? [element('p', { textContent: advice })] : []),
    element('p', { className: 'muted', textContent: 'Der Hinweis kann falsch sein. Bitte in OpenStreetMap nur ändern, was vor Ort, im Luftbild oder auf aktuellen Straßenfotos zu erkennen ist.' }),
    ...links(
      [object],
      `${items('tag_issue')}?osm_type=${type}&osm_id=${id}`,
      geometry.coordinates,
      { isTask: true },
    ),
  )
}

const boxAround = ({ x, y }, reach) => [[x - reach, y - reach], [x + reach, y + reach]]
const featureIn = (box) =>
  map.queryRenderedFeatures(box, { layers: Object.values(LAYERS).flatMap(({ ids }) => ids) })[0]
// Von überlappenden Gebieten das kleinste
const districtAt = (point) =>
  map
    .queryRenderedFeatures(point, { layers: ['districts'] })
    .sort((a, b) => a.properties.area_km2 - b.properties.area_km2)[0]

/** Wählt ein Gebiet auf der Karte aus. Der Ausschnitt bleibt, heranzoomen lässt sich im Fenster. */
async function pickPlace(id, lngLat) {
  highlight()
  await choosePlace(id, false)
  // Inzwischen kann etwas anderes gewählt sein.
  if (place?.id !== id) return
  const bounds = boundsOf(placeGeometry)
  const isCloser = map.cameraForBounds(bounds, FIT).zoom > map.getZoom()
  const zoom = element('button', { type: 'button', textContent: isCloser ? 'Heranzoomen' : 'Ganzes Gebiet zeigen' })
  zoom.addEventListener('click', () => {
    popup.remove()
    map.fitBounds(bounds, { ...FIT, animate: true, duration: 900 })
  })
  showPopup(lngLat, asDialog(details(
    place.name,
    [
      ['Stellplätze', number(place.capacity)],
      ['Straßenseiten erfasst', coverage(place.coverage_percent)],
    ],
    element('p', { className: 'links' }, zoom),
  )))
}

// Ohne Maus bliebe das zuletzt angetippte Gebiet hervorgehoben.
const canHover = matchMedia('(hover: hover)')
const hoverName = new maplibregl.Popup({
  closeButton: false, closeOnClick: false, focusAfterOpen: false, className: 'district-name',
})
let hovered
/** Hebt das Gebiet hervor, das ein Klick auswählen würde, und nennt seinen Namen. */
function highlight(district, lngLat) {
  const id = district?.properties.id
  if (id) hoverName.setLngLat(lngLat)
  if (id === hovered) return
  // Ein Filter würde bei jedem Wechsel die Kacheln neu aufbauen und der Maus hinterherhinken.
  const mark = (id, on) =>
    id && map.setFeatureState({ source: 'statistics', sourceLayer: 'api.statistics', id }, { hovered: on })
  mark(hovered, false)
  mark(id, true)
  hovered = id
  if (id) hoverName.setText(district.properties.name).addTo(map)
  else hoverName.remove()
}
map.on('mousemove', ({ point, lngLat, originalEvent }) => {
  if (!canHover.matches || !map.getLayer('districts')) return
  const isFree = !pen.active && !originalEvent.buttons && !featureIn(boxAround(point, 4))
  const district = isFree ? districtAt(point) : undefined
  // Das gewählte Gebiet ist schon umrandet und im Fenster benannt.
  highlight(district?.properties.id === place?.id ? undefined : district, lngLat)
})
map.on('mouseout', () => highlight())
map.on('zoomend', () => map.getZoom() >= MIN_ZOOM && highlight())

/**
 * Öffnet das Fenster neben dem Objekt und markiert es. Freigehaltene Flächen überlappen sich, dort gilt die Stelle.
 * Auch bei Stellplätzen gilt die Stelle: Ihre Kennung kann größer als 2^53 sein, gerundet träfe sie auch Nachbarn.
 */
function showBeside(lngLat, content, { source, layer: shown, properties, geometry }) {
  const spot = { cutout: { type: 'Point', coordinates: lngLat.toArray() }, space: geometry }[source]
  const isPoint = spot || geometry.type.endsWith('Point')
  const keys = source === 'tag_issue' ? ['osm_type', 'osm_id'] : ['id']
  const filter = ['all', ...keys.map((key) => ['==', ['get', key], properties[key]])]
  const sourceLayer = `api.${source}`
  // Ein Objekt kann in mehreren Kacheln liegen, jede enthält nur ihr Stück. Aus einem Link ist es schon ganz da.
  const pieces = spot || !shown ? [{ geometry: spot ?? geometry }] : map.querySourceFeatures(source, { sourceLayer, filter })
  const opened = showPopup(lngLat, asDialog(content))
  if (spot) map.getSource('spot').setData(spot)
  // Bänder liegen unter ihrer Ebene, Ringe über allen.
  const { ids } = LAYERS[source === 'kerb_line' && properties.status === 'no_parking' ? 'no_parking' : source]
  const before = isPoint ? 'place' : ids[0]
  markObject(map, spot ? { source: 'spot' } : { source, 'source-layer': sourceLayer, filter }, isPoint, width, before)
  opened.on('close', () => unmarkObject(map))
  const way = properties.way_id ?? (source === 'tag_issue' && properties.osm_type === 'W' ? properties.osm_id : undefined)
  if (way) showDirection(map, way, opened).catch(console.error)
  select(source, properties, lngLat, opened)
  return { opened, changed: keepBeside(map, opened, pieces.map((piece) => piece.geometry)) }
}

// Mit dem Finger trifft man schmale Streifen nicht genau. Erst die kleine Umgebung, damit das nächste Objekt gewinnt.
const TOUCH = [4, 8, 12, 16]
map.on('click', (event) => press(event, isTouch ? TOUCH : [4]))

/** Klick auf die Karte oder Enter am Fadenkreuz, `reaches` sind die Umgebungen in Pixeln von klein nach groß. */
function press(event, reaches) {
  if (pen.click(event)) return
  linked = undefined
  streets.drop()
  const boxes = reaches.map((reach) => boxAround(event.point, reach))
  const box = boxes.find((each) => featureIn(each) || streets.at(each)) ?? boxes.at(-1)
  const feature = featureIn(box)
  if (!feature) {
    const section = streets.at(box)
    if (section) {
      popup?.remove()
      streets.open(section, event.lngLat).catch(console.error)
      return
    }
    const district = districtAt(event.point)
    if (district) pickPlace(district.properties.id, event.lngLat).catch(console.error)
    return
  }
  const { source } = feature
  // Flächen überlappen sich, und zu einem Objekt kann es mehrere Hinweise geben.
  const all = source in LEGENDS ? map.queryRenderedFeatures(box, { layers: LAYERS[source].ids }) : []
  // Aus der Ferne liegen viele Punkte übereinander.
  if (source === 'tag_issue' && uniqueIssues(all).length > 3 && map.getZoom() < MIN_ZOOM) {
    map.easeTo({ center: event.lngLat, zoom: map.getZoom() + 2 })
    return
  }
  openFeature(feature, event.lngLat, all)
}

// Am Rand einer Kachel steht ein Hinweis doppelt.
const uniqueIssues = (found) =>
  [...new Map(found.map((one) => [ISSUE_KEYS.map((key) => one.properties[key]).join('|'), one])).values()]

/** Öffnet das Fenster zu einem Objekt der Karte oder der API. `all` sind alle Flächen oder Hinweise an der Stelle. */
function openFeature(feature, lngLat, all) {
  if (feature.source === 'cutout') {
    const found = all
      .map(({ properties: { reason, kind, streets } }) => {
        const name = REASONS[reason]?.[0] ?? reason
        return [kind ? `${name} (${KINDS[kind] ?? kind})` : name, streets ?? 'Straße ohne Namen']
      })
    // Fläche und Rand derselben Fläche nur einmal
    const unique = new Map(found.map((entry) => [entry.join('|'), entry])).values()
    const reasons = Map.groupBy(unique, ([, streets]) => streets)
    const content = details('Freigehaltene Fläche',
      [...reasons].map(([streets, entries]) => [streets, entries.map(([reason]) => reason)]),
      element('p', { className: 'muted', textContent: 'Hier werden keine Stellplätze gezählt.' }))
    showBeside(lngLat, content, feature)
    return
  }
  if (feature.source === 'tag_issue') {
    showBeside(lngLat, element('div', { className: 'issues' }, ...uniqueIssues(all).map(issue)), feature)
    return
  }
  const p = feature.properties
  const object = feature.source === 'parking_entrance'
    ? `node/${p.id}`
    : p.osm_id ? `${TYPES[p.osm_type]}/${p.osm_id}` : `way/${p.way_id}`
  // Die Kennung eines Stellplatzes rundet JavaScript, deshalb alle Plätze des Abschnitts.
  const query = feature.source === 'space' ? `segment_id=${p.segment_id}&limit=10000` : `id=${p.id}`
  // Die Seite von Parkstreifen und Stellplätzen kommt aus dem Straßennetz und wird nachgetragen.
  const segment = { segment: p.id, space: p.segment_id }[feature.source]
  const ownSide = p.side && lineSide(feature.geometry, p.side, lngLat)
  let sideText = segment ? element('div', { textContent: '…' }) : ownSide
  // Namen stammen aus OpenStreetMap, deshalb nur als Text einsetzen.
  // `more` ist die Garage zur Einfahrt oder der Parkstreifen zum Stellplatz und wird nachgetragen.
  const content = (more) => {
    const [title, entries] = DETAILS[feature.source]({ ...p, sideName: sideText }, more)
    return details(
      title,
      [...entries, osmId(object)],
      ...links([object], `${items(feature.source)}?${query}`, lngLat.toArray()),
    )
  }
  const { opened, changed } = showBeside(lngLat, content(), feature)
  if (segment) {
    networkSide(segment).catch(console.error).then((name) => {
      if (name ?? ownSide) sideText.textContent = name ?? ownSide
      else {
        sideText.closest('tr').remove()
        sideText = undefined
      }
    })
  }
  const more = {
    parking_entrance: () => lotOf(feature),
    space: async () => (await getJson(`${items('segment')}?id=${p.segment_id}`)).features?.[0]?.properties,
  }[feature.source]
  more?.().then((found) => {
    if (!found || !opened.isOpen()) return
    const next = asDialog(content(found))
    next.querySelector('details').open = opened.getElement().querySelector('details').open
    replaceContent(opened, next)
    changed() // Das Fenster ist jetzt höher.
  }).catch(console.error)
}

// Ebenen, auf die ein Link zeigen kann, mit der Form ihrer Kennung
const LINKABLE = {
  ...Object.fromEntries(['segment', 'space', 'parking_area', 'parking_lot', 'parking_entrance', 'kerb_line'].map((key) => [key, /^-?\d+$/])),
  cutout: /^$/,
  tag_issue: /^[NWR]\d+$/,
  street_section: /./,
}

/** Zerlegt `objekt` aus der Adresse, siehe select(). Bei unbrauchbaren Angaben leer. */
function parseLinked(text) {
  const [, source, key, x, y] = /^(\w+)\/(.*)\/(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)$/.exec(text) ?? []
  if (!Object.hasOwn(LINKABLE, source) || !LINKABLE[source].test(key) || Math.abs(x) > 180 || Math.abs(y) > 85) return undefined
  return { source, key, lngLat: new maplibregl.LngLat(Number(x), Number(y)) }
}

/** Freigehaltene Flächen an einer Stelle. Ein Klick trifft auch knapp daneben, deshalb notfalls im weiteren Umkreis. */
async function cutoutsAt({ lng, lat }) {
  for (const metres of [0.5, 12]) {
    const dy = metres / 111320
    const dx = dy / Math.cos((lat * Math.PI) / 180)
    const box = [[lng - dx, lat - dy], [lng + dx, lat - dy], [lng + dx, lat + dy], [lng - dx, lat + dy]]
    const url = `${items('cutout')}?${new URLSearchParams({ filter: `INTERSECTS(geom,${polygonText(box)})`, limit: 100 })}`
    const { features } = await getJson(url)
    if (features?.length) return features
  }
  return []
}

/** Öffnet das Objekt aus einem Link, siehe select(). Nach einer neuen Berechnung kann es fehlen. */
async function openLinked() {
  const own = linked
  const forget = () => {
    linked = undefined
    writeAddress()
  }
  const { source, key, lngLat } = parseLinked(own) ?? {}
  if (!source) return forget()
  const isStreet = source === 'street_section'
  const query = {
    tag_issue: { osm_type: key[0], osm_id: key.slice(1) },
    space: { segment_id: key, limit: LIMIT },
  }[source] ?? { id: key }
  const load = async () => (await getJson(`${items(source)}?${new URLSearchParams(query)}`)).features ?? []
  let found = (await (source === 'cutout' ? cutoutsAt(lngLat) : load())).map((feature) => ({ ...feature, source }))
  await loaded
  const isReady = !isStreet || (await streets.ready())
  if (linked !== own) return // Inzwischen ist etwas anderes gewählt.
  if (!hasPosition) map.jumpTo({ center: lngLat, zoom: 18 })
  // Der Absender kann die Karte nach dem Anklicken verschoben haben.
  else if (!map.getBounds().contains(lngLat)) map.jumpTo({ center: lngLat })
  if (source === 'space' || source === 'tag_issue') {
    const away = ({ geometry: { coordinates } }) => lngLat.distanceTo(maplibregl.LngLat.convert(coordinates))
    found.sort((a, b) => away(a) - away(b))
    // Hinweise zu einem Objekt können weit auseinanderliegen, gemeint sind die an dieser Stelle.
    found = found.filter((each) => away(each) < away(found[0]) + 0.1)
  }
  const [feature] = found
  if (!feature || !isReady) {
    forget()
    showPopup(lngLat, asDialog(details('Objekt nicht gefunden', [],
      element('p', { textContent: 'Der Link zeigt auf diese Stelle. Das Objekt gibt es so nicht mehr, vielleicht wurde es in OpenStreetMap geändert.' }))))
    return
  }
  if (isStreet) await streets.open(feature.properties, lngLat, [feature.geometry])
  else openFeature(feature, lngLat, found)
  if (popup?.isOpen()) showSpot(map, popup)
}

// ---- Fadenkreuz: die Karte mit der Tastatur bedienen

const REACH = 10 // Pixel, wie beim Zeichnen
const STEP = 14 // Pixel je Tastendruck, so liegt jede Stelle in Reichweite
const DIRECTIONS = { ArrowLeft: [-STEP, 0], ArrowRight: [STEP, 0], ArrowUp: [0, -STEP], ArrowDown: [0, STEP] }
const canvas = map.getCanvas()
const aimText = element('p', { className: 'aim', role: 'status' })
map.getContainer().append(element('div', { className: 'crosshair', ariaHidden: 'true' }), aimText)
let byKeyboard = false
let isTouch = false
let aiming = false

const middle = () => ({ lngLat: map.getCenter(), point: map.project(map.getCenter()), byKeyboard: true })

/** Nennt, was unter dem Fadenkreuz liegt und was Enter dort tut. */
function describeAim() {
  if (!aiming) return
  const event = middle()
  let text = pen.aim(event)
  if (!text) {
    const feature = featureIn(boxAround(event.point, REACH))
    const section = !feature && streets.at(boxAround(event.point, REACH))
    const district = !feature && districtAt(event.point)
    if (feature) {
      const [key, { label }] = Object.entries(LAYERS).find(([, { ids }]) => ids.includes(feature.layer.id))
      const kind = key === 'segment' ? `, ${named(theme, feature.properties[theme])}` : ''
      text = `${label}${kind}. Enter zeigt mehr.`
    } else if (section) text = `${streets.title(section)}. Enter zeigt mehr.`
    else if (district) text = `${district.properties.name}. Enter wählt das Gebiet aus.`
    else text = 'Hier ist nichts eingetragen. Pfeiltasten verschieben die Karte, gedrückt halten geht schneller. Plus und Minus zoomen.'
  }
  if (aimText.textContent !== text) aimText.textContent = text
}
function aim(on) {
  aiming = on
  map.getContainer().classList.toggle('aiming', on)
  if (on) loaded.then(describeAim)
  else aimText.textContent = ''
}

addEventListener('keydown', () => (byKeyboard = true), true)
addEventListener('pointerdown', ({ pointerType }) => {
  byKeyboard = false
  isTouch = pointerType === 'touch'
  if (aiming) aim(false)
}, true)
canvas.addEventListener('focus', () => byKeyboard && aim(true))
canvas.addEventListener('blur', () => aim(false))
canvas.addEventListener('keydown', (event) => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
  const direction = DIRECTIONS[event.key]
  if (direction && !aiming) aim(true)
  // Gedrückt gehalten verschiebt MapLibre in großen Schritten.
  if (direction && !event.repeat) map.panBy(direction, { animate: false })
  else if (event.key === 'Enter' && aiming) {
    if (!event.repeat) press(middle(), [REACH])
    describeAim()
  } else return
  event.preventDefault()
  event.stopPropagation()
})
map.on('move', () => aiming && pen.hover(middle()))
map.on('moveend', describeAim)
map.on('idle', describeAim)

for (const { ids } of [...Object.values(LAYERS), { ids: ['districts'] }]) {
  for (const id of ids) {
    map.on('mouseenter', id, () => (map.getCanvas().style.cursor = 'pointer'))
    map.on('mouseleave', id, () => (map.getCanvas().style.cursor = ''))
  }
}

update()
countVisible()
loadPlaces().catch(console.error)
loadRegionNames().catch(console.error)
const failed = (error) => {
  console.error(error)
  running?.abort()
  note('Die Auswahl aus dem Link ließ sich nicht laden. Bitte die Seite neu laden.')
}
async function openAddress() {
  if (wanted.place) await choosePlace(wanted.place, !hasPosition)
  else if (wanted.street) await chooseStreet(wanted.street, !hasPosition)
  else if (wanted.area) await chooseArea(wanted.area, !hasPosition)
  // Zuletzt, denn jede andere Auswahl schließt das Fenster.
  if (linked) await openLinked()
}
openAddress().catch(failed)
