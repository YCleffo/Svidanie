import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { contrastRatio } from '../shared/utils/brand-color'
import { themeCardColors, type BaseTheme } from '../shared/types/catalog'

/**
 * Automatic readability guard: every card theme pairs a saturated background
 * (--card-bg) with a text color (--card-ink). When a palette becomes too dark
 * or too saturated for its ink, the text must stay readable — this test fails
 * the build instead of shipping unreadable cards. Threshold: WCAG 2.1 AA 4.5:1.
 */
const cssFiles = ['app/assets/css/main.css', 'app/assets/css/site-layout.css']
const root = fileURLToPath(new URL('..', import.meta.url))

function collectThemePairs(): Array<{ theme: string; bg: string; ink: string }> {
  const pairs: Array<{ theme: string; bg: string; ink: string }> = []
  const blockRe = /(?:\[data-theme="([a-z-]+)"\]|\.invitation-card)\s*\{([^}]*)\}/g
  for (const file of cssFiles) {
    const css = readFileSync(`${root}/${file}`, 'utf8')
    for (const match of css.matchAll(blockRe)) {
      const [, theme, body = ''] = match
      const bg = body.match(/--card-bg:\s*(#[0-9a-fA-F]{6})/)?.[1]
      const ink = body.match(/--card-ink:\s*(#[0-9a-fA-F]{6})/)?.[1]
      if (bg && ink) pairs.push({ theme: theme ?? 'default', bg, ink })
    }
  }
  return pairs
}

describe('card theme text contrast', () => {
  const pairs = collectThemePairs()

  it('finds every declared card palette', () => {
    // 12 themes in main.css + navy/olive/berry + sage/cream/rose/default in site-layout.css.
    expect(pairs.length).toBeGreaterThanOrEqual(19)
    expect(new Set(pairs.map(pair => pair.theme)).size).toBe(pairs.length)
  })

  it.each(pairs)('$theme keeps text readable on its background', ({ bg, ink }) => {
    expect(contrastRatio(bg, ink)).toBeGreaterThanOrEqual(4.5)
  })

  it('template palette map matches the card CSS', () => {
    const byTheme = new Map(pairs.map(pair => [pair.theme, pair]))
    for (const [theme, pair] of Object.entries(themeCardColors) as Array<[BaseTheme, { surface: string, ink: string }]>) {
      const css = byTheme.get(theme)
      expect(css, 'theme in CSS: ' + theme).toBeDefined()
      expect(pair.surface).toBe(css!.bg)
      expect(pair.ink).toBe(css!.ink)
    }
  })
})