import { AlertTriangle, Clock3, Mountain, ShieldCheck } from 'lucide-react'
import { activityLabel, formatDistance, formatDuration, formatElevation } from '../lib/format'
import type { RouteCandidate, SavedRoute } from '../types'

export function RouteSummary({ route, imperial }: { route: RouteCandidate | SavedRoute; imperial: boolean }) {
  const knownSurfaces = Object.entries(route.surface_breakdown).sort((a, b) => b[1] - a[1])
  return (
    <>
      <div className="eyebrow">{activityLabel(route.activity)} · {route.fit_score}% route fit</div>
      {(route.preferences_relaxed || route.distance_quality !== 'ideal') && (
        <div className="route-quality-summary">
          {route.preferences_relaxed && <span>Preferences adjusted</span>}
          {route.distance_quality !== 'ideal' && <span>{route.distance_quality === 'fallback' ? 'Closest available distance' : 'Outside ideal distance range'}</span>}
        </div>
      )}
      <div className="metric-grid detail-metrics">
        <div><b>{formatDistance(route.distance_m, imperial)}</b><span>Distance</span></div>
        <div><b><Clock3 size={18} /> {formatDuration(route.duration_s)}</b><span>Estimated time</span></div>
        <div><b><Mountain size={18} /> {formatElevation(route.ascent_m, imperial)}</b><span>Elevation gain</span></div>
      </div>
      <section className="detail-section">
        <h2><ShieldCheck size={19} /> Why this route fits</h2>
        <ul className="check-list">
          {route.fit_reasons.map((reason) => <li key={reason}>{reason}</li>)}
        </ul>
      </section>
      <section className="detail-section">
        <h2>Surface estimate</h2>
        <div className="surface-bars">
          {knownSurfaces.map(([surface, percent]) => (
            <div key={surface}>
              <span>{surface.replaceAll('_', ' ')}</span><b>{percent}%</b>
              <i><em style={{ width: `${percent}%` }} /></i>
            </div>
          ))}
        </div>
      </section>
      {route.warnings.map((warning) => (
        <p className="warning-callout" key={warning.code}><AlertTriangle size={17} /> {warning.message}</p>
      ))}
      <p className="map-handoff-note">Navigation apps rebuild the path between waypoints, so their route may differ. GPX preserves the exact LoopScout line.</p>
    </>
  )
}
