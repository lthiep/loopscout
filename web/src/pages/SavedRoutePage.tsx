import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Copy, Edit3, Link2Off } from 'lucide-react'
import { useState } from 'react'
import { Navigate, useParams } from 'react-router-dom'
import { useAuth } from '../AuthContext'
import { RouteActions } from '../components/RouteActions'
import { RouteMap } from '../components/RouteMap'
import { RouteSummary } from '../components/RouteSummary'
import { api } from '../lib/api'
import { usesImperialByDefault } from '../lib/format'

export function SavedRoutePage() {
  const { id = '' } = useParams()
  const { user, loading } = useAuth()
  const queryClient = useQueryClient()
  const [renaming, setRenaming] = useState(false)
  const [name, setName] = useState('')
  const [copied, setCopied] = useState(false)
  const route = useQuery({ queryKey: ['route', id], queryFn: () => api.getRoute(id), enabled: Boolean(user && id) })
  const rename = useMutation({
    mutationFn: () => api.renameRoute(id, name),
    onSuccess: (updated) => { queryClient.setQueryData(['route', id], updated); setRenaming(false) },
  })
  const share = useMutation({
    mutationFn: () => route.data?.share_enabled ? api.disableShare(id).then(() => null) : api.enableShare(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['route', id] }),
  })
  if (!loading && !user) return <Navigate to="/signin" replace />
  if (route.isLoading) return <div className="center-state full-page">Loading route…</div>
  if (route.error || !route.data) return <div className="error-state full-page">{route.error?.message || 'Route not found'}</div>
  const item = route.data

  async function copyShare() {
    let url = item.share_url
    if (!url) url = (await api.enableShare(id)).share_url
    await navigator.clipboard.writeText(url)
    setCopied(true)
    setTimeout(() => setCopied(false), 1800)
    void queryClient.invalidateQueries({ queryKey: ['route', id] })
  }

  return (
    <div className="route-detail-page">
      <section className="detail-map"><RouteMap start={item.start} routes={[item]} selectedId={item.id} /></section>
      <section className="detail-panel">
        <div className="detail-title">
          <span className="eyebrow">{item.start_label || 'Saved route'}</span>
          {renaming ? (
            <form onSubmit={(event) => { event.preventDefault(); rename.mutate() }} className="rename-form"><input autoFocus value={name} onChange={(event) => setName(event.target.value)} /><button className="icon-button" aria-label="Save name"><Check size={18} /></button></form>
          ) : (
            <h1>{item.name}<button className="title-edit" onClick={() => { setName(item.name); setRenaming(true) }} aria-label="Rename route"><Edit3 size={17} /></button></h1>
          )}
        </div>
        <RouteSummary route={item} imperial={usesImperialByDefault()} />
        <RouteActions route={item} name={item.name} onGpx={() => void api.downloadGpx(item.id, item.name)} onShare={() => void copyShare()} />
        {copied && <p className="success-message"><Check size={16} /> Share link copied</p>}
        {item.share_enabled && (
          <button className="text-button danger" disabled={share.isPending} onClick={() => share.mutate()}><Link2Off size={16} /> Revoke public link</button>
        )}
        {item.share_url && <button className="share-url" onClick={() => void copyShare()}><Copy size={14} /> {item.share_url}</button>}
      </section>
    </div>
  )
}
