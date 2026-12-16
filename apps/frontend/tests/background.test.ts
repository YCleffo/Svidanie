import { describe, expect, it } from 'vitest'
import { defaultBackground, effects, paletteLabels } from '../shared/types/background'
import { backgroundColors, particles, spaceTwinkles } from '../shared/utils/background-particles'

describe('ambient particles', () => {
  it('implements every declared effect with deterministic bounded data', () => {
    expect(effects).toHaveLength(12)
    for (const effect of effects) {
      const config = { ...defaultBackground(), effect, density: 3 }
      const result = particles(config)
      expect(result).toEqual(particles(config))
      const large = ['hearts', 'flowers', 'petals', 'autumn', 'balloons'].includes(effect)
      expect(result).toHaveLength(effect === 'none' ? 0 : effect === 'sparkles' ? 54 : large ? 9 : 30)
      expect(particles(config, true)).toHaveLength(effect === 'none' ? 0 : effect === 'sparkles' ? 36 : large ? 6 : 18)
      for (const item of result) expect(Number.parseFloat(item.style['--alpha'])).toBeLessThanOrEqual(.8)
    }
  })
  it('changes speed, density and palette', () => {
    const config = { ...defaultBackground(), effect: 'snow' as const }
    expect(particles({ ...config, speed: 3 })[0]?.style['--duration']).not.toBe(particles(config)[0]?.style['--duration'])
    expect(particles({ ...config, palette: 'gold' })[0]?.style['--particle-color']).not.toBe(particles(config)[0]?.style['--particle-color'])
    expect(particles({ ...config, density: 1 })).toHaveLength(10)
  })
  it('keeps every base palette and adds a saturated variant with distinct colors', () => {
    for (const [base, vivid] of [['pastel', 'pastel-vivid'], ['warm', 'warm-vivid'], ['cool', 'cool-vivid'], ['gold', 'gold-vivid'], ['rainbow', 'rainbow-vivid']] as const) {
      expect(paletteLabels[base]).toBeTruthy()
      expect(paletteLabels[vivid]).toBeTruthy()
      expect(paletteLabels[vivid]).not.toBe(paletteLabels[base])
      expect(backgroundColors({ effect: 'snow', palette: vivid })).not.toEqual(backgroundColors({ effect: 'snow', palette: base }))
    }
    expect(backgroundColors({ effect: 'snow', palette: 'auto' })).toEqual(backgroundColors({ effect: 'snow', palette: 'cool-vivid' }))
  })
})

describe('reference-inspired motion', () => {
  it('separates snow depth and gives flowers large visible shapes', () => {
    const snow = particles({ ...defaultBackground(), effect: 'snow' })
    expect(new Set(snow.map(item => item.depth))).toEqual(new Set([0, 1, 2]))
    const flowers = particles({ ...defaultBackground(), effect: 'flowers' }, true, 400)
    expect(flowers).toHaveLength(4)
    expect(flowers.every(item => parseFloat(item.style['--size']) >= 36)).toBe(true)
    expect(flowers.every(item => parseFloat(item.style['--delay']) < 0)).toBe(true)
    expect(particles({ ...defaultBackground(), effect: 'flowers' }, true, 800)[0]?.style['--duration']).not.toBe(flowers[0]?.style['--duration'])
  })
})

it('independently shuffles phase bins and separates layer seeds for all effects', () => {
  for (const effect of effects.filter(item => item !== 'none')) {
    const config = { ...defaultBackground(), effect, density: 3 }
    const result = particles(config, false, 844, 53)
    const phases = result.map(item => -parseFloat(item.style['--delay']) / parseFloat(item.style['--duration']))
    const bins = phases.map(phase => Math.floor(phase * result.length))
    expect(new Set(bins).size).toBe(result.length)
    expect(bins).not.toEqual([...bins].sort((a, b) => a - b))
    expect(bins).not.toEqual([...bins].sort((a, b) => b - a))
    expect(result).toEqual(particles(config, false, 844, 53))
    expect(result).not.toEqual(particles(config, false, 844, 17))
  }
})

it('keeps stars and sparkles distributed independently of motion phase and layer height', () => {
  for (const effect of ['stars', 'sparkles'] as const) {
    const config = { ...defaultBackground(), effect }
    const result = particles(config, false, 844, 53)
    const positions = result.map(item => parseFloat(item.style['--y']))
    expect(Math.min(...positions)).toBeLessThan(30)
    expect(Math.max(...positions)).toBeGreaterThan(70)
    expect(result.every(item => parseFloat(item.style['--size']) >= 10)).toBe(true)
    expect(result).toEqual(particles(config, false, 54, 53))
    expect(particles({ ...config, speed: 3 }, false, 844, 53)[0]?.style['--duration']).not.toBe(result[0]?.style['--duration'])
  }
})
it('sparkles use larger depth bands and increased density without exceeding limits', () => {
  const config = { ...defaultBackground(), effect: 'sparkles' as const, density: 3 }
  const desktop = particles(config)
  expect(desktop).toHaveLength(54)
  expect(particles(config, true)).toHaveLength(36)
  expect(Math.min(...desktop.map(item => parseFloat(item.style['--size'])))).toBeGreaterThanOrEqual(14)
  expect(Math.max(...desktop.map(item => parseFloat(item.style['--size'])))).toBeGreaterThan(30)
})


it('reserves nonintersecting animation envelopes and edge safe zones for twinkles', () => {
  for (const effect of ['sparkles', 'stars'] as const) for (const [width, height] of [[78,54],[240,180],[320,320],[390,844],[1280,900]] as const) {
    for (const seed of [0, 17, 53, 142]) {
      const input = particles({ ...defaultBackground(), effect, density: 3 }, width < 640, height, seed)
      const positioned = spaceTwinkles(input, width, height)
      expect(positioned.length).toBeGreaterThan(0)
      const bounds = positioned.map(({ style }) => ({
        x: parseFloat(style['--x']), y: parseFloat(style['--y']), r: parseFloat(style['--size']) * .82 + 10,
      }))
      for (const [i, a] of bounds.entries()) {
        expect(a.x - a.r).toBeGreaterThanOrEqual(1.99)
        expect(a.y - a.r).toBeGreaterThanOrEqual(1.99)
        expect(a.x + a.r).toBeLessThanOrEqual(width - 1.99)
        expect(a.y + a.r).toBeLessThanOrEqual(height - 1.99)
        for (const b of bounds.slice(i + 1)) expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThanOrEqual(a.r + b.r + 3.99)
      }
    }
  }
})
