import { Apple, Download, ExternalLink, Share2 } from 'lucide-react'
import { appleMapsUrl, downloadCandidateGpx, googleMapsUrl } from '../lib/export'
import type { RouteCandidate, SavedRoute } from '../types'

interface Props {
  route: RouteCandidate | SavedRoute
  name?: string
  onShare?: () => void
  gpxUrl?: string
  onGpx?: () => void
}

export function RouteActions({ route, name, onShare, gpxUrl, onGpx }: Props) {
  return (
    <div className="route-actions">
      {onGpx ? (
        <button className="secondary-button" onClick={onGpx}><Download size={17} /> GPX</button>
      ) : gpxUrl ? (
        <a className="secondary-button" href={gpxUrl}><Download size={17} /> GPX</a>
      ) : (
        <button className="secondary-button" onClick={() => downloadCandidateGpx(route as RouteCandidate, name)}>
          <Download size={17} /> GPX
        </button>
      )}
      <a className="secondary-button" href={googleMapsUrl(route)} target="_blank" rel="noreferrer">
        <ExternalLink size={17} /> Google Maps
      </a>
      <a className="secondary-button" href={appleMapsUrl(route)} target="_blank" rel="noreferrer">
        <Apple size={17} /> Apple Maps
      </a>
      {onShare && <button className="secondary-button" onClick={onShare}><Share2 size={17} /> Share</button>}
    </div>
  )
}
