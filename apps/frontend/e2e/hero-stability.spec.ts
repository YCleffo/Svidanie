import { expect, test } from '@playwright/test'

for (const width of [320, 390, 800, 801, 1024, 1440]) {
  test('hero geometry stays stable across every occasion and audience at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/')
    await page.evaluate(() => document.fonts.ready)
    const geometry = () => page.evaluate(() => {
      const rect = (selector: string) => {
        const el = document.querySelector<HTMLElement>(selector)!
        const r = el.getBoundingClientRect()
        return [r.x + scrollX, r.y + scrollY, r.width, r.height]
      }
      const card = document.querySelector<HTMLElement>('.landing-card-wrap')!
      const inner = card.querySelector<HTMLElement>('.invitation-card')!
      const css = getComputedStyle(card)
      const inside = getComputedStyle(inner)
      const title = document.querySelector<HTMLElement>('.landing-title')!
      return {
        hero: rect('.landing-hero'), cta: rect('.landing-cta-wrap'),
        switcher: rect('.recipient-switch'), card: rect('.landing-card-wrap'),
        copy: rect('.landing-copy'), headingOverflow: title.scrollWidth > title.clientWidth + 1,
        pageOverflow: document.documentElement.scrollWidth > innerWidth,
        padding: css.padding, radius: css.borderRadius, innerRadius: inside.borderRadius,
        outlineRadius: getComputedStyle(inner, '::before').borderRadius,
      }
    })
    const baseline = await geometry()
    for (const [label, mood] of [
      ['Свидание', 'date'], ['День рождения', 'birthday'],
      ['8 марта', 'spring'], ['Новый год', 'winter'],
    ]) {
      await page.locator('.landing-category').filter({ hasText: label }).click()
      await expect(page.locator('.landing-page')).toHaveAttribute('data-mood', mood!)
      for (const audience of ['her', 'him']) {
        await page.locator('.recipient-radio[value="' + audience + '"]').check()
        await expect(page.locator('.landing-page')).toHaveAttribute('data-audience', audience)
        const current = await geometry()
        expect(current.headingOverflow).toBe(false)
        expect(current.pageOverflow).toBe(false)
        expect(current.padding).toBe('8px')
        expect(current.radius).toBe('36px')
        expect(current.innerRadius).toBe('28px')
        expect(current.outlineRadius).toBe('19px')
        for (const key of ['hero', 'cta', 'switcher', 'card'] as const) {
          current[key].forEach((value, index) => {
            expect(Math.abs(value - baseline[key][index]!), mood + '/' + audience + ' ' + key + '[' + index + ']').toBeLessThanOrEqual(1)
          })
        }
        if (width > 800) expect(current.copy[0]! + current.copy[2]!).toBeLessThan(current.card[0]!)
        else expect(current.copy[1]! + current.copy[3]!).toBeLessThan(current.card[1]!)
      }
    }
  })
}
