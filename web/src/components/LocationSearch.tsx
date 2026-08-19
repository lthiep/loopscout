import { LocateFixed, MapPin, Search } from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import { api } from '../lib/api'
import type { Coordinate, GeocodeResult } from '../types'

interface Props {
  label: string
  proximity: Coordinate
  onSelect: (result: GeocodeResult) => void
  onCoordinate: (coordinate: Coordinate, fallbackLabel: string) => void
}

export function LocationSearch({ label, proximity, onSelect, onCoordinate }: Props) {
  const listId = useId()
  const [query, setQuery] = useState(label)
  const [committed, setCommitted] = useState(true)
  const [results, setResults] = useState<GeocodeResult[]>([])
  const [activeIndex, setActiveIndex] = useState(-1)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    setQuery(label)
    setCommitted(true)
  }, [label])

  useEffect(() => {
    const trimmed = query.trim()
    if (committed || trimmed.length < 3) {
      setResults([])
      setBusy(false)
      return
    }
    const controller = new AbortController()
    setBusy(true)
    const timer = window.setTimeout(async () => {
      setError('')
      try {
        const nextResults = await api.searchLocations(trimmed, proximity, controller.signal)
        setResults(nextResults)
        setActiveIndex(nextResults.length ? 0 : -1)
      } catch (reason) {
        if (reason instanceof DOMException && reason.name === 'AbortError') return
        setError(reason instanceof Error ? reason.message : 'Could not search locations')
      } finally {
        if (!controller.signal.aborted) setBusy(false)
      }
    }, 300)
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [committed, proximity, query])

  function choose(result: GeocodeResult) {
    setQuery(result.label)
    setCommitted(true)
    setResults([])
    setError('')
    onSelect(result)
  }

  function locate() {
    if (!navigator.geolocation) {
      setError('This browser does not support location access.')
      return
    }
    setBusy(true)
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        onCoordinate({ lat: coords.latitude, lon: coords.longitude }, 'Current location')
        setResults([])
        setBusy(false)
      },
      () => {
        setError('Location access was denied. Search or place a pin instead.')
        setBusy(false)
      },
      { enableHighAccuracy: true, timeout: 10_000 },
    )
  }

  return (
    <div className="location-search">
      <label htmlFor="location-query">Start location</label>
      <div className="search-row">
        <div className="input-with-icon">
          <MapPin size={17} />
          <input
            id="location-query"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded={results.length > 0}
            aria-controls={listId}
            aria-activedescendant={activeIndex >= 0 ? `${listId}-${activeIndex}` : undefined}
            value={query}
            placeholder="Search an address, landmark, or city"
            autoComplete="off"
            onChange={(event) => {
              setQuery(event.target.value)
              setCommitted(false)
            }}
            onKeyDown={(event) => {
              if (event.key === 'ArrowDown' && results.length) {
                event.preventDefault()
                setActiveIndex((index) => Math.min(index + 1, results.length - 1))
              } else if (event.key === 'ArrowUp' && results.length) {
                event.preventDefault()
                setActiveIndex((index) => Math.max(index - 1, 0))
              } else if (event.key === 'Enter' && activeIndex >= 0) {
                event.preventDefault()
                choose(results[activeIndex])
              } else if (event.key === 'Escape') {
                setResults([])
              }
            }}
          />
          {busy && <span className="search-spinner" aria-label="Searching" />}
        </div>
        <button
          className="icon-button"
          type="button"
          onClick={() => setCommitted(false)}
          disabled={busy || query.trim().length < 3}
          aria-label="Search"
        >
          <Search size={18} />
        </button>
        <button
          className="icon-button"
          type="button"
          onClick={locate}
          disabled={busy}
          aria-label="Use current location"
        >
          <LocateFixed size={18} />
        </button>
      </div>
      {error && <p className="field-error" role="alert">{error} Try again or place a pin.</p>}
      {!busy && !error && !committed && query.trim().length >= 3 && results.length === 0 && (
        <p className="search-hint">No matching places found.</p>
      )}
      {results.length > 0 && (
        <div className="search-results" id={listId} role="listbox">
          {results.map((result, index) => (
            <button
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === activeIndex}
              className={index === activeIndex ? 'active' : ''}
              key={result.id}
              type="button"
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => choose(result)}
            >
              <MapPin size={15} />
              <span><b>{result.primary}</b><small>{result.secondary}</small></span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
