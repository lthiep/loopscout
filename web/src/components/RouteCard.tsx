import { AlertTriangle, ArrowUpRight, Check, Clock3, Mountain } from 'lucide-react'
import { activityLabel, formatDistance, formatDuration, formatElevation } from '../lib/format'
import type { RouteCandidate } from '../types'

interface Props {
  route: RouteCandidate
  index: number
  selected: boolean
  imperial: boolean
  onSelect: () => void
}

export function RouteCard({ route, index, selected, imperial, onSelect }: Props) {
  return (
    <button className={`route-card ${selected ? 'selected' : ''}`} onClick={onSelect}>
      <div className="route-card-top">
        <span className={`route-swatch route-${index + 1}`} />
        <div>
          <strong>{activityLabel(route.activity)} option {index + 1}</strong>
          <span>{route.fit_score}% route fit</span>
        </div>
        {selected ? <span className="selected-check"><Check size={16} /></span> : <ArrowUpRight size={18} />}
      </div>
      <div className="metric-grid compact-metrics">
        <div><b>{formatDistance(route.distance_m, imperial)}</b><span>distance</span></div>
        <div><b><Clock3 size={14} /> {formatDuration(route.duration_s)}</b><span>estimated</span></div>
        <div><b><Mountain size={14} /> {formatElevation(route.ascent_m, imperial)}</b><span>climbing</span></div>
      </div>
      <div className="reason-list">
        {route.fit_reasons.slice(0, 2).map((reason) => <span key={reason}>{reason}</span>)}
        {route.distance_quality !== 'ideal' && <span className="quality-chip">Distance differs</span>}
        {route.preferences_relaxed && <span className="quality-chip">Preferences adjusted</span>}
      </div>
      {route.warnings.length > 0 && (
        <p className="route-card-warning"><AlertTriangle size={13} /> {route.warnings[0].message}</p>
      )}
    </button>
  )
}
