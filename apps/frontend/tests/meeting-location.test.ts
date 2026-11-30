import { describe, expect, it } from 'vitest'
import { addressResults, mapLinks, point } from '../shared/utils/meeting-location'

describe('meeting location', () => {
  it('validates and rounds coordinates, without changing free text', () => {
    expect(point(91, 0)).toBeNull()
    expect(point(0, Infinity)).toBeNull()
    expect(point(0, -181)).toBeNull()
    const location = point(55.123456789, 37.123456789)!
    expect(location.latitude).toBe(55.123457)
    expect(mapLinks('Наше место', location)[1]?.href).toContain('55.123457%2C37.123457')
    expect(mapLinks('Наше место')[1]?.href).toContain(encodeURIComponent('Наше место'))
  })
  it('validates provider results and ignores malformed entries', () => {
    expect(addressResults({ results: [{ lat: '55', lon: 37, formatted: 'Bad' }, { lat: 55, lon: 37, formatted: 'Address' }, { lat: 91, lon: 37, formatted: 'Bad' }] })).toEqual([{ latitude: 55, longitude: 37, address: 'Address', source: 'geoapify' }])
    expect(addressResults(null)).toEqual([])
  })
})