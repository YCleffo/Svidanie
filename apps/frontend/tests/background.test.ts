import { describe, expect, it } from 'vitest'
import { defaultBackground, effects } from '../shared/types/background'
import { particles } from '../shared/utils/background-particles'

describe('ambient particles', () => {
  it('implements every declared effect with deterministic bounded data', () => {
    expect(effects).toHaveLength(12)
    for (const effect of effects) {
      const config = { ...defaultBackground(), effect, density: 3 }
      const result = particles(config)
      expect(result).toEqual(particles(config))
      expect(result).toHaveLength(effect === 'none' ? 0 : 30)
      expect(particles(config, true)).toHaveLength(effect === 'none' ? 0 : 18)
      for (const item of result) expect(Number.parseFloat(item.style['--alpha'])).toBeLessThanOrEqual(.8)
    }
  })
  it('changes speed, density and palette', () => {
    const config = { ...defaultBackground(), effect: 'snow' as const }
    expect(particles({ ...config, speed: 3 })[0]?.style['--duration']).not.toBe(particles(config)[0]?.style['--duration'])
    expect(particles({ ...config, palette: 'gold' })[0]?.style['--particle-color']).not.toBe(particles(config)[0]?.style['--particle-color'])
    expect(particles({ ...config, density: 1 })).toHaveLength(10)
  })
})
