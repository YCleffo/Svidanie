import { describe, expect, it } from 'vitest'
import { brandForeground, brandInk } from '../shared/utils/brand-color'

describe('brand color', () => {
  it('selects contrasting foreground', () => {
    expect(brandForeground('#ffffff')).toBe('#000000')
    expect(brandForeground('#000000')).toBe('#ffffff')
    expect(brandInk('#ffffff')).toBe('#30252a')
  })
})
