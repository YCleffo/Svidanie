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
        copy: rect('.landing-copy'), how: rect('.landing-how'), categories: rect('section[aria-labelledby="categories-title"]'), checkout: rect('#checkout'), headingOverflow: title.scrollWidth > title.clientWidth + 1,
        pageOverflow: document.documentElement.scrollWidth > innerWidth,
        padding: css.padding, radius: css.borderRadius, innerRadius: inside.borderRadius,
        outlineRadius: getComputedStyle(inner, '::before').borderRadius,
      }
    })
    const baseline = await geometry()
    for (const [label, mood] of [
      ['Свидание', 'date'], ['День рождения', 'birthday'],
      ['8 Марта', 'spring'], ['Новый год', 'winter'], ['День святого Валентина', 'valentine'],
    ]) {
      await page.locator('.recipient-radio[value="her"]').check()
      const button = page.locator('button.landing-category').filter({ hasText: label })
      await button.scrollIntoViewIfNeeded()
      const before = await page.evaluate(() => scrollY)
      await button.click()
      await expect.poll(() => page.evaluate(() => scrollY)).toBeCloseTo(before, 0)
      await expect(page.locator('.landing-page')).toHaveAttribute('data-mood', mood!)
      for (const audience of ['her', 'him']) {
        await page.locator('.recipient-radio[value="' + audience + '"]').check()
        await expect(page.locator('.landing-page')).toHaveAttribute('data-audience', audience)
        if (mood === 'spring') await expect(page.locator('.landing-page')).toHaveAttribute('data-mood', audience === 'him' ? 'defender' : 'spring')
        const current = await geometry()
        expect(current.headingOverflow).toBe(false)
        expect(current.pageOverflow).toBe(false)
        expect(current.padding).toBe('8px')
        expect(current.radius).toBe('36px')
        expect(current.innerRadius).toBe('28px')
        expect(current.outlineRadius).toBe('19px')
        for (const key of ['hero', 'cta', 'switcher', 'card', 'how', 'categories', 'checkout'] as const) {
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


for (const width of [390, 1440]) {
  test('clicking all holiday cards with normal motion preserves the scroll position at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/')
    await page.evaluate(() => document.fonts.ready)
    const root = page.locator('.landing-page')
    for (const audience of ['her', 'him']) {
      await page.locator('.recipient-radio[value="' + audience + '"]').check()
      await expect(root).toHaveAttribute('data-audience', audience)
      const cards = page.locator('button.landing-category')
      await expect(cards).toHaveCount(5)
      for (let i = 0; i < 5; i++) {
        const card = cards.nth(i)
        await card.scrollIntoViewIfNeeded()
        const snapshot = () => page.evaluate(() => {
          const section = document.querySelector('section[aria-labelledby="categories-title"]')!.getBoundingClientRect()
          return [scrollY, section.top, section.height]
        })
        const before = await snapshot()
        await card.click()
        await expect(card).toHaveAttribute('aria-pressed', 'true')
        await page.waitForTimeout(500)
        const after = await snapshot()
        after.forEach((value, index) => expect(Math.abs(value - before[index]!)).toBeLessThanOrEqual(1))
      }
    }
  })
}
