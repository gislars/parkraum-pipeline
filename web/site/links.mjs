// Verweise vom Fenster der Karte zu OpenStreetMap, zu Editoren und zu den Daten

import { element } from './common.mjs'
import { josmPlace, sendToJosm } from './josm.mjs'

const OSM = 'https://www.openstreetmap.org'

const link = (textContent, title, href) =>
  element('a', { href, target: '_blank', rel: 'noopener', textContent, title })
/** Verweis auf ein Objekt in OpenStreetMap, `object` wie way/123 */
export const osmLink = (object, text) => link(text, 'In OpenStreetMap ansehen', `${OSM}/${object}`)

/**
 * Zeile mit Verweisen und die Meldung von JOSM. `objects` wie way/123, `place` ist die angeklickte Stelle,
 * `points` sind Stellen, deren Umgebung JOSM laden soll.
 */
export function links(objects, json, place, points = [place]) {
  const isSingle = objects.length === 1
  const status = element('p', { className: 'muted', role: 'status' })
  // Als Verweis lässt er sich auch dann öffnen, wenn der Browser die Anfrage der Seite an JOSM sperrt.
  const josm = link('JOSM', isSingle ? 'In JOSM bearbeiten' : `Alle ${objects.length} Objekte in JOSM bearbeiten`, josmPlace(objects, points))
  josm.addEventListener('click', async (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey) return
    event.preventDefault()
    status.textContent = 'JOSM lädt …'
    status.textContent = (await sendToJosm(josm.href)) ?? 'An JOSM übergeben.'
  })
  // openstreetmap.org und iD nehmen in der Adresse nur ein Objekt an, bei mehreren zeigt iD die Stelle.
  const [lon, lat] = place.map((value) => value.toFixed(5))
  const target = isSingle ? `&${objects[0].replace('/', '=')}` : `#map=19/${lat}/${lon}`
  const row = element(
    'p',
    { className: 'links' },
    ...(isSingle ? [osmLink(objects[0], 'OSM')] : []),
    link('iD', isSingle ? 'Im Browser mit iD bearbeiten' : 'Diese Stelle im Browser mit iD bearbeiten', `${OSM}/edit?editor=id${target}`),
    josm,
    // Nicht „JSON“, das liest sich neben JOSM fast gleich.
    link('Daten', 'Berechnete Daten als JSON', json),
  )
  return [row, status]
}
