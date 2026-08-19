import { useMutation, useQuery } from '@tanstack/react-query'
import { Bike, Footprints, LoaderCircle, RefreshCw, Save, SlidersHorizontal } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { LocationSearch } from '../components/LocationSearch'
import { RouteActions } from '../components/RouteActions'
import { RouteCard } from '../components/RouteCard'
import { RouteMap } from '../components/RouteMap'
import { ApiError, api } from '../lib/api'
import { formatDistance, inputDistanceToMeters, usesImperialByDefault } from '../lib/format'
import type { Activity, Coordinate, GeocodeResult, HillPreference, RouteCandidate, SurfacePreference } from '../types'

const DEFAULT_START = { lat: 37.7694, lon: -122.4862 }
const generationStages = ['Checking nearby paths', 'Comparing route surfaces', 'Ranking distinct loops']

function formatCooldown(seconds: number) {
  if (seconds < 60) return `${seconds}s`
  const minutes = Math.floor(seconds / 60)
  const remainingSeconds = seconds % 60
  return `${minutes}m ${remainingSeconds.toString().padStart(2, '0')}s`
}

export function PlannerPage() {
  const navigate = useNavigate()
  const reverseRequest = useRef(0)
  const [start, setStart] = useState<Coordinate>(DEFAULT_START)
  const [startLabel, setStartLabel] = useState('Golden Gate Park, San Francisco')
  const [activity, setActivity] = useState<Activity>('running')
  const [distance, setDistance] = useState(5)
  const [imperial, setImperial] = useState(usesImperialByDefault)
  const [surface, setSurface] = useState<SurfacePreference>('mixed')
  const [hills, setHills] = useState<HillPreference>('neutral')
  const [routes, setRoutes] = useState<RouteCandidate[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [message, setMessage] = useState('')
  const [locationStatus, setLocationStatus] = useState('')
  const [generationStage, setGenerationStage] = useState(0)
  const [sheetOpen, setSheetOpen] = useState(true)
  const [cooldownUntil, setCooldownUntil] = useState(0)
  const [cooldownSeconds, setCooldownSeconds] = useState(0)
  const selected = useMemo(
    () => routes.find((route) => route.candidate_id === selectedId) ?? routes[0],
    [routes, selectedId],
  )
  const quota = useQuery({
    queryKey: ['provider-quota'],
    queryFn: api.providerQuota,
    retry: false,
    refetchOnWindowFocus: false,
  })

  const generate = useMutation({
    mutationFn: () =>
      api.generate({
        start,
        start_label: startLabel,
        activity,
        distance_m: inputDistanceToMeters(distance, imperial),
        surface_preference: surface,
        hill_preference: hills,
        units: imperial ? 'imperial' : 'metric',
      }),
    onSuccess: (data) => {
      setRoutes(data.candidates)
      setSelectedId(data.candidates[0]?.candidate_id ?? '')
      setMessage(data.message ?? '')
      setSheetOpen(true)
    },
    onError: (error) => {
      if (error instanceof ApiError && error.retryAfterSeconds) {
        setCooldownUntil(Date.now() + error.retryAfterSeconds * 1000)
      }
    },
    onSettled: () => void quota.refetch(),
  })

  useEffect(() => {
    const retryAfter = quota.data?.retry_after_seconds
    if (retryAfter) {
      setCooldownUntil((current) => Math.max(current, Date.now() + retryAfter * 1000))
    }
  }, [quota.data?.retry_after_seconds])

  useEffect(() => {
    const update = () => setCooldownSeconds(Math.max(0, Math.ceil((cooldownUntil - Date.now()) / 1000)))
    update()
    if (cooldownUntil <= Date.now()) return
    const timer = window.setInterval(update, 1000)
    return () => window.clearInterval(timer)
  }, [cooldownUntil])

  useEffect(() => {
    if (!generate.isPending) {
      setGenerationStage(0)
      return
    }
    const timer = window.setInterval(
      () => setGenerationStage((stage) => Math.min(stage + 1, generationStages.length - 1)),
      1500,
    )
    return () => window.clearInterval(timer)
  }, [generate.isPending])

  const save = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error('Select a route first')
      const defaultName = `${activity === 'running' ? 'Run' : 'Ride'} from ${startLabel.split(',')[0]}`
      return api.saveRoute(selected, defaultName, surface, hills)
    },
    onSuccess: (route) => navigate(`/routes/${route.id}`),
  })

  function chooseActivity(next: Activity) {
    setActivity(next)
    setSurface(next === 'running' ? 'mixed' : 'paved')
    setDistance(next === 'running' ? 5 : 15)
    setRoutes([])
    setSelectedId('')
  }

  function chooseLocation(result: GeocodeResult) {
    reverseRequest.current += 1
    setStart(result.coordinate)
    setStartLabel(result.label)
    setRoutes([])
    setSelectedId('')
    setLocationStatus('Start location updated')
  }

  async function moveStart(coordinate: Coordinate, fallbackLabel = 'Selected map point') {
    const requestNumber = ++reverseRequest.current
    setStart(coordinate)
    setStartLabel(fallbackLabel)
    setRoutes([])
    setSelectedId('')
    setLocationStatus('Finding the address for this point')
    try {
      const result = await api.reverseLocation(coordinate)
      if (requestNumber !== reverseRequest.current) return
      setStartLabel(result.label)
      setLocationStatus('Start location updated')
    } catch {
      if (requestNumber !== reverseRequest.current) return
      setLocationStatus('Using the selected coordinates')
    }
  }

  function useCurrentLocation() {
    if (!navigator.geolocation) {
      setLocationStatus('This browser does not support location access')
      return
    }
    setLocationStatus('Getting your current location')
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => void moveStart({ lat: coords.latitude, lon: coords.longitude }, 'Current location'),
      () => setLocationStatus('Location access was denied'),
      { enableHighAccuracy: true, timeout: 10_000 },
    )
  }

  return (
    <div className="planner-page map-first">
      <section className={`planner-panel floating-panel ${sheetOpen ? 'open' : 'collapsed'}`}>
        <button
          type="button"
          className="mobile-sheet-handle"
          onClick={() => setSheetOpen((open) => !open)}
          aria-expanded={sheetOpen}
        >
          <span />
          <b>{routes.length ? `${routes.length} routes found` : 'Plan a loop'}</b>
        </button>

        <div className="planner-scroll-content">
          <div className="planner-intro compact-intro">
            <span className="eyebrow"><SlidersHorizontal size={14} /> Route planner</span>
            <h1>Find your way<br />out and back.</h1>
            <p>Choose a start, distance, and the conditions you prefer.</p>
          </div>

          <form onSubmit={(event) => { event.preventDefault(); generate.mutate() }}>
            <LocationSearch
              label={startLabel}
              proximity={start}
              onSelect={chooseLocation}
              onCoordinate={(coordinate, fallback) => void moveStart(coordinate, fallback)}
            />
            {locationStatus && <p className="location-status">{locationStatus}</p>}
            <fieldset>
              <legend>Activity</legend>
              <div className="segmented two">
                <button type="button" className={activity === 'running' ? 'active' : ''} onClick={() => chooseActivity('running')}>
                  <Footprints size={18} /> Running
                </button>
                <button type="button" className={activity === 'road_biking' ? 'active' : ''} onClick={() => chooseActivity('road_biking')}>
                  <Bike size={19} /> Road biking
                </button>
              </div>
            </fieldset>
            <div className="field-row">
              <label className="distance-field">
                <span>Target distance</span>
                <div><input type="number" min={activity === 'running' ? 1 : imperial ? 4 : 5} max={activity === 'running' ? (imperial ? 31 : 50) : (imperial ? 124 : 200)} step="0.5" value={distance} onChange={(event) => setDistance(Number(event.target.value))} /><b>{imperial ? 'mi' : 'km'}</b></div>
              </label>
              <label className="unit-field">
                <span>Units</span>
                <select value={imperial ? 'imperial' : 'metric'} onChange={(event) => { const nextImperial = event.target.value === 'imperial'; setDistance(Number((distance * (nextImperial ? 0.621371 : 1.609344)).toFixed(1))); setImperial(nextImperial) }}>
                  <option value="imperial">Miles</option><option value="metric">Kilometers</option>
                </select>
              </label>
            </div>
            <div className="field-row">
              <label><span>Surface</span><select value={surface} onChange={(event) => setSurface(event.target.value as SurfacePreference)}><option value="paved">Prefer paved</option><option value="mixed">Mixed is fine</option>{activity === 'running' && <option value="trail_friendly">Prefer paths and trails</option>}</select></label>
              <label><span>Hills</span><select value={hills} onChange={(event) => setHills(event.target.value as HillPreference)}><option value="avoid">Avoid hills</option><option value="neutral">No preference</option><option value="prefer">Prefer hills</option></select></label>
            </div>
            {quota.data && (
              <div className="quota-status" aria-label="GraphHopper test API usage">
                <span>Test API budget</span>
                <b>{quota.data.estimated_daily_used.toFixed(1)} / {quota.data.daily_limit.toFixed(0)} credits</b>
                <small>{quota.data.estimated_daily_remaining.toFixed(1)} usable today · {quota.data.minute_used.toFixed(1)} / {quota.data.minute_limit.toFixed(0)} this minute</small>
              </div>
            )}
            <button className="primary-button generate-button" type="submit" disabled={generate.isPending || distance <= 0 || cooldownSeconds > 0}>
              {generate.isPending ? <><LoaderCircle className="spin" size={19} /> {generationStages[generationStage]}</> : cooldownSeconds > 0 ? <>Try again in {formatCooldown(cooldownSeconds)}</> : routes.length ? <><RefreshCw size={18} /> Generate different routes</> : <>Generate routes</>}
            </button>
            {generate.error && (
              <div className="generation-error" role="alert">
                <b>{generate.error instanceof ApiError && generate.error.code === 'provider_rate_limited' ? 'Route generation temporarily paused' : 'Routes could not be generated'}</b>
                <p>{generate.error.message}</p>
                {!(generate.error instanceof ApiError && generate.error.code === 'provider_rate_limited') && (
                  <button type="button" onClick={() => { setSurface(activity === 'running' ? 'mixed' : 'paved'); setHills('neutral') }}>Use broader preferences</button>
                )}
              </div>
            )}
          </form>

          {routes.length > 0 && (
            <div className="route-results">
              <div className="results-heading"><div><span className="eyebrow">Routes found</span><h2>Compare your options</h2></div><span>{formatDistance(inputDistanceToMeters(distance, imperial), imperial)} target</span></div>
              {message && <p className="inline-message">{message}</p>}
              <div className="route-card-list">
                {routes.map((route, index) => (
                  <RouteCard key={route.candidate_id} route={route} index={index} selected={route.candidate_id === selected?.candidate_id} imperial={imperial} onSelect={() => setSelectedId(route.candidate_id)} />
                ))}
              </div>
              {selected && (
                <>
                  <div className="selection-actions">
                    <button className="primary-button" disabled={save.isPending} onClick={() => save.mutate()}><Save size={17} /> {save.isPending ? 'Saving' : 'Save route'}</button>
                    <RouteActions route={selected} name={`${startLabel.split(',')[0]} loop`} />
                  </div>
                  {save.error && <p className="form-error">{save.error.message}</p>}
                </>
              )}
            </div>
          )}
        </div>
      </section>

      <section className="map-panel full-map" aria-label="Route map">
        <RouteMap
          start={start}
          routes={routes}
          selectedId={selected?.candidate_id}
          imperial={imperial}
          onSelect={setSelectedId}
          onStartChange={(coordinate) => void moveStart(coordinate)}
          onRequestLocation={useCurrentLocation}
        />
        {!routes.length && !generate.isPending && <div className="map-tip">Click the map or drag the start marker</div>}
        {generate.isPending && (
          <div className="map-generation-overlay" aria-live="polite">
            <LoaderCircle className="spin" size={20} />
            <div><b>{generationStages[generationStage]}</b><span>This can take several seconds</span></div>
          </div>
        )}
      </section>
    </div>
  )
}
