import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api'
import { LocationSearch } from './LocationSearch'

vi.mock('../lib/api', () => ({
  api: {
    searchLocations: vi.fn(),
  },
}))

afterEach(() => vi.clearAllMocks())

describe('LocationSearch', () => {
  it('autocompletes a location and supports keyboard selection', async () => {
    vi.mocked(api.searchLocations).mockResolvedValue([
      {
        id: 'place:1',
        label: 'Space Needle, 400 Broad Street, Seattle, Washington',
        primary: 'Space Needle',
        secondary: '400 Broad Street, Seattle, Washington',
        coordinate: { lat: 47.6205, lon: -122.3493 },
        place_type: 'attraction',
        bbox: null,
      },
    ])
    const onSelect = vi.fn()

    render(
      <LocationSearch
        label="Golden Gate Park"
        proximity={{ lat: 37.7694, lon: -122.4862 }}
        onSelect={onSelect}
        onCoordinate={vi.fn()}
      />,
    )

    const input = screen.getByRole('combobox')
    fireEvent.change(input, { target: { value: 'Space Needle' } })
    await waitFor(() => expect(screen.getByText('Space Needle')).toBeTruthy())
    fireEvent.keyDown(input, { key: 'Enter' })

    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({ id: 'place:1' }))
  })
})
