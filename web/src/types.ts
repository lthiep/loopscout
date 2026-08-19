import type { components } from './generated/api'

export type Activity = components['schemas']['Activity']
export type SurfacePreference = components['schemas']['SurfacePreference']
export type HillPreference = components['schemas']['HillPreference']
export type Coordinate = components['schemas']['Coordinate']
export type RouteInstruction = components['schemas']['RouteInstruction']
export type RouteWarning = components['schemas']['RouteWarning']
export type RoutePreferences = components['schemas']['RoutePreferences']
type ApiRouteCandidate = components['schemas']['RouteCandidate']

// Pydantic marks defaulted response collections optional in OpenAPI. The API always
// serializes them, so the UI narrows those fields once at its contract boundary.
export type RouteCandidate = ApiRouteCandidate & {
  instructions: RouteInstruction[]
  surface_breakdown: Record<string, number>
  fit_reasons: string[]
  warnings: RouteWarning[]
}

export type SavedRoute = components['schemas']['SavedRouteResponse']
export type GeocodeResult = components['schemas']['GeocodeResult']

export type GenerateRouteRequest = Omit<components['schemas']['GenerateRouteRequest'], 'units'> & {
  units: 'metric' | 'imperial'
}
