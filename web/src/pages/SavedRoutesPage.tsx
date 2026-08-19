import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bike, Footprints, Map, Plus, Trash2 } from 'lucide-react'
import { Link, Navigate } from 'react-router-dom'
import { useAuth } from '../AuthContext'
import { api } from '../lib/api'
import { formatDistance, formatElevation, usesImperialByDefault } from '../lib/format'

export function SavedRoutesPage() {
  const { user, loading } = useAuth()
  const queryClient = useQueryClient()
  const imperial = usesImperialByDefault()
  const routes = useQuery({ queryKey: ['saved-routes'], queryFn: api.listRoutes, enabled: Boolean(user) })
  const remove = useMutation({
    mutationFn: api.deleteRoute,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['saved-routes'] }),
  })
  if (!loading && !user) return <Navigate to="/signin" replace />

  return (
    <div className="content-page">
      <div className="page-heading">
        <div><span className="eyebrow">Your route library</span><h1>Saved loops</h1><p>Routes worth finding again.</p></div>
        <Link className="primary-button" to="/"><Plus size={17} /> Plan a loop</Link>
      </div>
      {routes.isLoading && <div className="center-state">Loading your routes…</div>}
      {routes.error && <div className="error-state">{routes.error.message}</div>}
      {routes.data?.length === 0 && (
        <div className="empty-state"><span><Map size={29} /></span><h2>No saved loops yet</h2><p>Generate a route and save your favorite to see it here.</p><Link className="primary-button" to="/">Scout a route</Link></div>
      )}
      <div className="saved-grid">
        {routes.data?.map((route) => (
          <article className="saved-card" key={route.id}>
            <Link to={`/routes/${route.id}`}>
              <div className="saved-card-art"><span>{route.activity === 'running' ? <Footprints /> : <Bike />}</span><i /></div>
              <div className="saved-card-body">
                <span className="eyebrow">{route.start_label || 'Saved loop'}</span>
                <h2>{route.name}</h2>
                <div className="saved-metrics"><b>{formatDistance(route.distance_m, imperial)}</b><span>{formatElevation(route.ascent_m, imperial)} climb</span><span>{route.fit_score}% fit</span></div>
              </div>
            </Link>
            <button className="delete-route" onClick={() => { if (window.confirm(`Delete “${route.name}”?`)) remove.mutate(route.id) }} aria-label={`Delete ${route.name}`}><Trash2 size={16} /></button>
          </article>
        ))}
      </div>
    </div>
  )
}
