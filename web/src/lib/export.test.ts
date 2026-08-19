import { describe, expect, it } from 'vitest'
import { appleMapsUrl, googleMapsUrl } from './export'
import type { RouteCandidate } from '../types'

const route: RouteCandidate = {
  candidate_id: 'route-1',
  generation_id: 'generation-1',
  activity: 'running',
  start: { lat: 37.7, lon: -122.4 },
  start_label: 'San Francisco',
  requested_distance_m: 5000,
  distance_m: 5100,
  duration_s: 1800,
  ascent_m: 40,
  descent_m: 40,
  geometry: [{ lat: 37.7, lon: -122.4 }, { lat: 37.71, lon: -122.41 }],
  handoff_waypoints: [
    { lat: 37.71, lon: -122.41 },
    { lat: 37.72, lon: -122.42 },
    { lat: 37.73, lon: -122.43 },
    { lat: 37.74, lon: -122.44 },
  ],
  instructions: [],
  surface_breakdown: { paved: 100 },
  fit_score: 90,
  fit_reasons: [],
  warnings: [],
  distance_quality: 'ideal',
  requested_preferences: { surface_preference: 'mixed', hill_preference: 'neutral' },
  applied_preferences: { surface_preference: 'mixed', hill_preference: 'neutral' },
  preferences_relaxed: false,
}

describe('map handoff links', () => {
  it('builds a Google walking loop with no more than three waypoints', () => {
    const url = new URL(googleMapsUrl(route))
    expect(url.searchParams.get('travelmode')).toBe('walking')
    expect(url.searchParams.get('origin')).toBe(url.searchParams.get('destination'))
    expect(url.searchParams.get('waypoints')?.split('|')).toHaveLength(3)
  })

  it('builds an Apple walking loop', () => {
    const url = new URL(appleMapsUrl(route))
    expect(url.searchParams.get('mode')).toBe('walking')
    expect(url.searchParams.getAll('waypoint')).toHaveLength(3)
  })
})
