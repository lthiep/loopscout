import type { Coordinate, RouteCandidate, SavedRoute } from '../types'

type ExportableRoute = RouteCandidate | SavedRoute

const coord = (point: Coordinate) => `${point.lat.toFixed(6)},${point.lon.toFixed(6)}`

export function googleMapsUrl(route: ExportableRoute) {
  const params = new URLSearchParams({
    api: '1',
    origin: coord(route.start),
    destination: coord(route.start),
    travelmode: route.activity === 'running' ? 'walking' : 'bicycling',
    dir_action: 'navigate',
  })
  if (route.handoff_waypoints.length) {
    params.set('waypoints', route.handoff_waypoints.slice(0, 3).map(coord).join('|'))
  }
  return `https://www.google.com/maps/dir/?${params.toString()}`
}

export function appleMapsUrl(route: ExportableRoute) {
  const params = new URLSearchParams({
    source: coord(route.start),
    destination: coord(route.start),
    mode: route.activity === 'running' ? 'walking' : 'cycling',
  })
  route.handoff_waypoints.slice(0, 3).forEach((point) => params.append('waypoint', coord(point)))
  return `https://maps.apple.com/directions?${params.toString()}`
}

const escapeXml = (value: string) =>
  value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')

export function downloadCandidateGpx(route: RouteCandidate, name = 'LoopScout route') {
  const points = route.geometry
    .map((point) => `<trkpt lat="${point.lat}" lon="${point.lon}"></trkpt>`)
    .join('')
  const xml = `<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="LoopScout" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>${escapeXml(name)}</name><type>${route.activity}</type><trkseg>${points}</trkseg></trk></gpx>`
  const url = URL.createObjectURL(new Blob([xml], { type: 'application/gpx+xml' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${name.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}.gpx`
  link.click()
  URL.revokeObjectURL(url)
}
