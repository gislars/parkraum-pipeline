// Verweise vom Fenster der Karte zu OpenStreetMap, zu Editoren und zu den Daten

import { element } from './common.mjs'
import { josmPlace, sendToJosm } from './josm.mjs'

const OSM = 'https://www.openstreetmap.org'

const link = (textContent, href) => element('a', { href, target: '_blank', rel: 'noopener', textContent })
/** Verweis auf ein Objekt in OpenStreetMap, `object` wie way/123 */
export const osmLink = (object, text) => link(text, `${OSM}/${object}`)
/** Überschrift eines Fensters. Gehört es zu genau einem Objekt, führt sie zu OpenStreetMap. */
export const titleLink = (objects, text) =>
  objects.length === 1 ? Object.assign(osmLink(objects[0], text), { title: 'In OpenStreetMap ansehen' }) : text

/** Straßenfotos rund um eine Stelle. Ob es dort welche gibt, zeigt erst die Karte des Dienstes. */
const photos = (lat, lon) =>
  element('p', { className: 'choices photos' },
    'Straßenfotos: ',
    link('Mapillary', `https://www.mapillary.com/app/?lat=${lat}&lng=${lon}&z=18`),
    ' · ',
    link('Panoramax', `https://api.panoramax.xyz/#focus=map&map=18/${lat}/${lon}`))

/**
 * Verweise zu OpenStreetMap, zu Straßenfotos, zu den Editoren und zu den Daten, dazu die Meldung von JOSM.
 * Bearbeiten ist nur für wenige gedacht und deshalb zugeklappt, außer mit `isTask`. `objects` wie way/123, `place` ist
 * die angeklickte Stelle, `points` sind Stellen, deren Umgebung JOSM laden soll.
 */
export function links(objects, json, place, { points = [place], isTask = false } = {}) {
  const isSingle = objects.length === 1
  const status = element('p', { className: 'muted', role: 'status' })
  // Als Verweis lässt er sich auch dann öffnen, wenn der Browser die Anfrage der Seite an JOSM sperrt.
  const josm = link(isSingle ? 'In JOSM bearbeiten' : `Alle ${objects.length} Objekte in JOSM bearbeiten`, josmPlace(objects, points))
  josm.addEventListener('click', async (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey) return
    event.preventDefault()
    status.textContent = 'JOSM lädt …'
    status.textContent = (await sendToJosm(josm.href)) ?? 'An JOSM übergeben.'
  })
  // openstreetmap.org und iD nehmen in der Adresse nur ein Objekt an, bei mehreren zeigt iD die Stelle.
  const [lon, lat] = place.map((value) => value.toFixed(5))
  const target = isSingle ? `&${objects[0].replace('/', '=')}` : `#map=19/${lat}/${lon}`
  const row = (className, node) => element('li', { className }, node)
  const more = [
    element('ul', { className: 'choices' },
      row('', link(`${isSingle ? 'Im' : 'Stelle im'} Browser bearbeiten (iD)`, `${OSM}/edit?editor=id${target}`)),
      row('josm', josm),
      row('', link('Berechnete Werte ansehen (JSON)', json))),
    status,
  ]
  return [
    // Sonst ist die Überschrift der Verweis. Bei einer Aufgabe nennt sie das Problem, nicht das Objekt.
    ...(isTask && isSingle ? [element('p', { className: 'choices' }, osmLink(objects[0], 'In OpenStreetMap ansehen'))] : []),
    photos(lat, lon),
    ...(isTask ? more : [element('details', {}, element('summary', { textContent: 'Bearbeiten und Rohdaten' }), ...more)]),
  ]
}
