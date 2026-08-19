import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { RouteActions } from '../components/RouteActions'
import { RouteMap } from '../components/RouteMap'
import { RouteSummary } from '../components/RouteSummary'
import { api } from '../lib/api'
import { usesImperialByDefault } from '../lib/format'

export function SharedRoutePage() {
  const { token = '' } = useParams()
  const route = useQuery({ queryKey: ['shared-route', token], queryFn: () => api.getSharedRoute(token), enabled: Boolean(token) })
  if (route.isLoading) return <div className="center-state full-page">Opening shared route…</div>
  if (route.error || !route.data) return <div className="error-state full-page">This share link is invalid or has been revoked.</div>
  const item = route.data
  return (
    <div className="route-detail-page">
      <section className="detail-map"><RouteMap start={item.start} routes={[item]} selectedId={item.id} /></section>
      <section className="detail-panel">
        <div className="detail-title"><span className="eyebrow">Shared LoopScout route</span><h1>{item.name}</h1><p>{item.start_label}</p></div>
        <RouteSummary route={item} imperial={usesImperialByDefault()} />
        <RouteActions route={item} name={item.name} gpxUrl={api.sharedGpxUrl(token)} />
      </section>
    </div>
  )
}
