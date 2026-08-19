import type { Activity } from '../types'

export const usesImperialByDefault = () => {
  const locale = navigator.language || 'en-US'
  return locale.endsWith('-US') || locale.endsWith('-LR') || locale.endsWith('-MM')
}

export const formatDistance = (meters: number, imperial: boolean, digits = 1) =>
  imperial
    ? `${(meters / 1609.344).toFixed(digits)} mi`
    : `${(meters / 1000).toFixed(digits)} km`

export const inputDistanceToMeters = (value: number, imperial: boolean) =>
  Math.round(value * (imperial ? 1609.344 : 1000))

export const formatElevation = (meters: number, imperial: boolean) =>
  imperial ? `${Math.round(meters * 3.28084)} ft` : `${Math.round(meters)} m`

export const formatDuration = (seconds: number) => {
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min`
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return `${hours}h ${rest.toString().padStart(2, '0')}m`
}

export const activityLabel = (activity: Activity) =>
  activity === 'running' ? 'Run' : 'Road ride'
