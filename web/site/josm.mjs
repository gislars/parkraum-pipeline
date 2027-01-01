// OSM-Objekte und Hinweise dazu an Editoren übergeben: Fernsteuerung von JOSM und GPX-Datei

import { extent } from './common.mjs'

export const TYPES = { N: 'node', W: 'way', R: 'relation' }
const JOSM = 'http://127.0.0.1:8111'
// Mehr Objekte arbeitet niemand am Stück ab, und die Adresse würde zu lang.
export const MAX_OBJECTS = 1000

/** Lädt die Umgebung aller Stellen und wählt dort Objekte aus, `objects` wie way/123. */
export function josmPlace(objects, points) {
  const [[west, south], [east, north]] = extent(points).toArray()
  // Die OSM-API liefert nur Ways mit einem Punkt im Ausschnitt, deshalb nicht zu knapp.
  const dy = 0.0015
  const dx = dy / Math.cos((south * Math.PI) / 180)
  const query = new URLSearchParams({
    left: (west - dx).toFixed(6),
    right: (east + dx).toFixed(6),
    top: (north + dy).toFixed(6),
    bottom: (south - dy).toFixed(6),
    select: objects.map((object) => object.replace('/', '')).join(','),
  })
  return `${JOSM}/load_and_zoom?${query}`
}

/** Kennungen der betroffenen Objekte, jedes nur einmal: Zu einem Objekt kann es mehrere Hinweise geben. */
export const objectsOf = (features) => [
  ...new Set(features.map(({ properties: { osm_type: type, osm_id: id } }) => `${type.toLowerCase()}${id}`)),
]

/** Lädt nur die Objekte selbst, in eine eigene Ebene neben angefangener Arbeit. */
export const josmObjects = (objects) =>
  `${JOSM}/load_object?new_layer=true&layer_name=Parkraum-Hinweise&relation_members=true&objects=${objects.join(',')}`

/** Schickt einen Befehl an JOSM und liefert eine Meldung, wenn er scheitert. JOSM antwortet erst nach dem Laden. */
export async function sendToJosm(url) {
  try {
    const { ok } = await fetch(url)
    return ok ? null : 'JOSM hat die Anfrage abgelehnt.'
  } catch {
    return 'JOSM antwortet nicht. Läuft es, ist in seinen Einstellungen die Fernsteuerung aktiviert, und darf diese Seite auf das lokale Netzwerk zugreifen?'
  }
}

const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }
const escape = (text) => String(text).replace(/[&<>"]/g, (sign) => ENTITIES[sign])

/** GPX-Datei mit einem Wegpunkt je Hinweis, `describe` liefert Titel und Prüffrage. */
export function gpx(features, describe) {
  const points = features.map(({ geometry: { coordinates: [lon, lat] }, properties: p }) => {
    const { title, advice } = describe(p)
    const side = { left: 'linke Seite', right: 'rechte Seite' }[p.side]
    const text = [side ? `${p.detail} (${side})` : p.detail, advice].filter(Boolean).join('\n')
    const object = `${TYPES[p.osm_type]}/${p.osm_id}`
    return `  <wpt lat="${lat}" lon="${lon}">
    <name>${escape(title)}</name>
    <desc>${escape(text)}</desc>
    <link href="https://www.openstreetmap.org/${object}"><text>${object}</text></link>
    <type>${escape(p.code)}</type>
  </wpt>
`
  })
  return `<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="Parkraum" xmlns="http://www.topografix.com/GPX/1/1">
  <metadata>
    <name>Hinweise zu OSM-Daten</name>
    <desc>Hinweise können falsch sein. Nur ändern, was vor Ort, im Luftbild oder auf aktuellen Straßenfotos zu erkennen ist.</desc>
    <copyright author="OpenStreetMap-Mitwirkende"><license>https://opendatacommons.org/licenses/odbl/1-0/</license></copyright>
  </metadata>
${points.join('')}</gpx>
`
}
