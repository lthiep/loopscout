import { isDevAuth, supabase } from './supabase'
import type {
  GenerateRouteRequest,
  GeocodeResult,
  RouteCandidate,
  SavedRoute,
  SurfacePreference,
  HillPreference,
} from '../types'

const API_URL = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000' : '')

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
    readonly retryAfterSeconds?: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export interface ProviderQuotaStatus {
  provider: string
  daily_limit: number
  daily_reserve: number
  estimated_daily_used: number
  estimated_daily_remaining: number
  minute_limit: number
  minute_used: number
  reset_at: string
  retry_after_seconds: number | null
}

async function authHeaders(): Promise<Record<string, string>> {
  if (isDevAuth) return { 'X-Dev-User': 'local-demo-user' }
  const session = (await supabase!.auth.getSession()).data.session
  return session ? { Authorization: `Bearer ${session.access_token}` } : {}
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      ...(await authHeaders()),
      ...init.headers,
    },
  })
  if (!response.ok) {
    let message = 'Something went wrong'
    let code: string | undefined
    let retryAfterSeconds = Number(response.headers.get('Retry-After')) || undefined
    try {
      const payload = await response.json() as {
        detail?: string | { code?: string; message?: string; retry_after_seconds?: number | null }
      }
      if (typeof payload.detail === 'string') {
        message = payload.detail
      } else if (payload.detail) {
        message = payload.detail.message || message
        code = payload.detail.code
        retryAfterSeconds = payload.detail.retry_after_seconds || retryAfterSeconds
      }
    } catch {
      // Preserve the generic message when the server returns no JSON body.
    }
    throw new ApiError(message, response.status, code, retryAfterSeconds)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

async function download(path: string, name: string) {
  const response = await fetch(`${API_URL}${path}`, { headers: await authHeaders() })
  if (!response.ok) throw new Error('Could not download this route')
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = `${name.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}.gpx`
  link.click()
  URL.revokeObjectURL(url)
}

export const api = {
  generate: (payload: GenerateRouteRequest) =>
    request<{ candidates: RouteCandidate[]; message: string | null }>('/v1/routes/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  providerQuota: () => request<ProviderQuotaStatus>('/v1/provider/quota'),
  searchLocations: (query: string, proximity?: { lat: number; lon: number }, signal?: AbortSignal) => {
    const params = new URLSearchParams({ q: query, limit: '6' })
    if (proximity) {
      params.set('proximity_lat', String(proximity.lat))
      params.set('proximity_lon', String(proximity.lon))
    }
    return request<GeocodeResult[]>(`/v1/locations/search?${params}`, { signal })
  },
  reverseLocation: (coordinate: { lat: number; lon: number }, signal?: AbortSignal) =>
    request<GeocodeResult>(
      `/v1/locations/reverse?lat=${coordinate.lat}&lon=${coordinate.lon}`,
      { signal },
    ),
  listRoutes: () => request<SavedRoute[]>('/v1/routes'),
  getRoute: (id: string) => request<SavedRoute>(`/v1/routes/${id}`),
  getSharedRoute: (token: string) => request<SavedRoute>(`/v1/shared/${token}`),
  saveRoute: (
    candidate: RouteCandidate,
    name: string,
    surfacePreference: SurfacePreference,
    hillPreference: HillPreference,
  ) =>
    request<SavedRoute>('/v1/routes', {
      method: 'POST',
      body: JSON.stringify({
        name,
        candidate,
        surface_preference: surfacePreference,
        hill_preference: hillPreference,
      }),
    }),
  renameRoute: (id: string, name: string) =>
    request<SavedRoute>(`/v1/routes/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ name }),
    }),
  deleteRoute: (id: string) => request<void>(`/v1/routes/${id}`, { method: 'DELETE' }),
  enableShare: (id: string) =>
    request<{ share_url: string }>(`/v1/routes/${id}/share`, { method: 'POST' }),
  disableShare: (id: string) =>
    request<void>(`/v1/routes/${id}/share`, { method: 'DELETE' }),
  downloadGpx: (id: string, name: string) => download(`/v1/routes/${id}/gpx`, name),
  sharedGpxUrl: (token: string) => `${API_URL}/v1/shared/${token}/gpx`,
}
