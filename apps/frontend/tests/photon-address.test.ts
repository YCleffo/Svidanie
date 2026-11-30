import { describe, expect, it } from 'vitest'
import { photonAddress } from '../shared/utils/photon-address'
describe('Photon address', () => {
  it('formats an address and handles missing results', () => {
    expect(photonAddress({ features: [{ properties: { city: 'Москва', street: 'Тверская', housenumber: '1', state: 'Москва', country: 'Россия' } }] })).toBe('Москва, Тверская, 1, Россия')
    expect(photonAddress({ features: [] })).toBe('')
    expect(photonAddress(null)).toBe('')
    expect(photonAddress({ features: [{ properties: { city: 123, country: 'Россия' } }] })).toBe('Россия')
  })
})