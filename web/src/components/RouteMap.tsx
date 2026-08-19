import { Layers3, LocateFixed, Scan } from 'lucide-react'
import maplibregl from 'maplibre-gl'
import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import Map, { Layer, Marker, NavigationControl, Source, type MapRef } from 'react-map-gl/maplibre'
import { formatDistance } from '../lib/format'
import type { Coordinate, RouteCandidate, SavedRoute } from '../types'

type DisplayRoute = RouteCandidate | SavedRoute

interface RouteMapProps {
  start: Coordinate
  routes?: DisplayRoute[]
  selectedId?: string
  imperial?: boolean
  onSelect?: (id: string) => void
  onStartChange?: (coordinate: Coordinate) => void
  onRequestLocation?: () => void
}

const colors = ['#0f5b4f', '#3d9fc2', '#71a99d']
const standardStyle = import.meta.env.VITE_MAP_STYLE_URL || 'https://tiles.openfreemap.org/styles/liberty'
const lightStyle = 'https://tiles.openfreemap.org/styles/positron'

export function RouteMap({
  start,
  routes = [],
  selectedId,
  imperial = false,
  onSelect,
  onStartChange,
  onRequestLocation,
}: RouteMapProps) {
  const mapRef = useRef<MapRef>(null)
  const [mapStyle, setMapStyle] = useState(standardStyle)
  const routeData = useMemo(
    () => ({
      type: 'FeatureCollection' as const,
      features: routes.map((route, index) => {
        const id = 'id' in route ? route.id : route.candidate_id
        return {
          type: 'Feature' as const,
          properties: { id, color: colors[index % colors.length], selected: id === selectedId },
          geometry: {
            type: 'LineString' as const,
            coordinates: route.geometry.map((point) => [point.lon, point.lat]),
          },
        }
      }),
    }),
    [routes, selectedId],
  )

  const fitRoutes = useCallback(() => {
    const map = mapRef.current
    const points = routes.flatMap((route) => route.geometry)
    if (!map || !points.length) return
    const bounds = points.reduce(
      (value, point) => value.extend([point.lon, point.lat]),
      new maplibregl.LngLatBounds([points[0].lon, points[0].lat], [points[0].lon, points[0].lat]),
    )
    map.fitBounds(bounds, { padding: 72, duration: 650 })
  }, [routes])

  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    if (routes.length) fitRoutes()
    else map.flyTo({ center: [start.lon, start.lat], zoom: 13, duration: 500 })
  }, [fitRoutes, routes.length, start])

  return (
    <div className="route-map-shell">
      <Map
        ref={mapRef}
        initialViewState={{ longitude: start.lon, latitude: start.lat, zoom: 12.5 }}
        mapStyle={mapStyle}
        onClick={(event) => {
          const feature = event.features?.[0]
          if (feature?.properties?.id && onSelect) onSelect(String(feature.properties.id))
          else if (onStartChange) onStartChange({ lat: event.lngLat.lat, lon: event.lngLat.lng })
        }}
        interactiveLayerIds={routes.length ? ['route-lines'] : []}
        cursor={routes.length ? 'pointer' : onStartChange ? 'crosshair' : 'grab'}
        attributionControl={{ compact: true }}
      >
        <NavigationControl position="bottom-right" showCompass />
        <Source id="routes" type="geojson" data={routeData}>
          <Layer
            id="route-casing"
            type="line"
            paint={{
              'line-color': '#fafdff',
              'line-width': ['case', ['get', 'selected'], 9, 6],
              'line-opacity': ['case', ['get', 'selected'], 1, 0.72],
            }}
            layout={{ 'line-cap': 'round', 'line-join': 'round' }}
          />
          <Layer
            id="route-lines"
            type="line"
            paint={{
              'line-color': ['get', 'color'],
              'line-width': ['case', ['get', 'selected'], 5, 3],
              'line-opacity': ['case', ['get', 'selected'], 1, 0.58],
            }}
            layout={{ 'line-cap': 'round', 'line-join': 'round' }}
          />
          <Layer
            id="route-direction"
            type="symbol"
            filter={['==', ['get', 'selected'], true]}
            layout={{
              'symbol-placement': 'line',
              'symbol-spacing': 90,
              'text-field': '›',
              'text-size': 18,
              'text-keep-upright': false,
              'text-rotation-alignment': 'map',
            }}
            paint={{ 'text-color': '#fafdff', 'text-halo-color': '#103f38', 'text-halo-width': 1 }}
          />
        </Source>
        <Marker
          longitude={start.lon}
          latitude={start.lat}
          anchor="bottom"
          draggable={Boolean(onStartChange)}
          onDragEnd={(event) => onStartChange?.({ lat: event.lngLat.lat, lon: event.lngLat.lng })}
        >
          <div className="start-marker" aria-label="Route start"><span /></div>
        </Marker>
        {routes.map((route, index) => {
          const id = 'id' in route ? route.id : route.candidate_id
          const midpoint = route.geometry[Math.floor(route.geometry.length / 2)]
          if (!midpoint) return null
          return (
            <Marker key={`badge-${id}`} longitude={midpoint.lon} latitude={midpoint.lat}>
              <button
                className={`map-route-badge ${id === selectedId ? 'selected' : ''}`}
                style={{ '--route-color': colors[index % colors.length] } as CSSProperties}
                onClick={(event) => { event.stopPropagation(); onSelect?.(id) }}
                aria-label={`Select route ${index + 1}`}
              >
                {index + 1}
              </button>
            </Marker>
          )
        })}
      </Map>

      <div className="map-toolbar" aria-label="Map controls">
        {onRequestLocation && (
          <button onClick={onRequestLocation} title="Use current location"><LocateFixed size={18} /></button>
        )}
        {routes.length > 0 && <button onClick={fitRoutes} title="Fit all routes"><Scan size={18} /></button>}
        <button
          onClick={() => setMapStyle((style) => style === standardStyle ? lightStyle : standardStyle)}
          title="Change map style"
        >
          <Layers3 size={18} />
        </button>
      </div>

      {routes.length > 0 && (
        <div className="map-route-legend" aria-label="Route legend">
          {routes.map((route, index) => {
            const id = 'id' in route ? route.id : route.candidate_id
            return (
              <button key={id} className={id === selectedId ? 'selected' : ''} onClick={() => onSelect?.(id)}>
                <i style={{ background: colors[index % colors.length] }} />
                <span>Route {index + 1}</span>
                <b>{formatDistance(route.distance_m, imperial)}</b>
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
