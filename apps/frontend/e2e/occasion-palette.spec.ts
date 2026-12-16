import { openMobilePreview } from './helpers/mobile-preview'
import { expect, test, type Page } from '@playwright/test'

// Chromium can report the hovered pseudo-element while the document has a pointer over it.
async function expectViewportAccent(page: Page, expected: string) {
  await expect.poll(() => page.evaluate(accent => {
    const probe = document.createElement('span')
    document.body.append(probe)
    const normalize = (value: string) => {
      probe.style.color = value
      return getComputedStyle(probe).color
    }
    const allowed = [accent, 'color-mix(in srgb, ' + accent + ' 85%, black)', 'color-mix(in srgb, ' + accent + ' 72%, black)'].map(normalize)
    const actual = getComputedStyle(document.documentElement, '::-webkit-scrollbar-thumb').backgroundColor
    probe.remove()
    return allowed.includes(actual)
  }, expected)).toBe(true)
}

for (const width of [390, 1440]) {
  test('occasion and audience change the real palette and mascot at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/')
    const root = page.locator('.landing-page')
    const mascot = page.locator('.cta-mascot')
    const accent = () => root.evaluate(el => getComputedStyle(el).getPropertyValue('--occasion-accent').trim())
    const palettes = new Set<string>()
    for (const [label, mood, character] of [
      ['Свидание', 'date', 'date'],
      ['День рождения', 'birthday', 'birthday'],
      ['8 Марта', 'spring', 'spring'],
      ['День святого Валентина', 'valentine', 'valentine'],
      ['Новый год', 'winter', 'winter'],
    ]) {
      await page.locator('.recipient-radio[value="her"]').check()
      await page.locator('.landing-category').filter({ hasText: label }).click()
      await expect(root).toHaveAttribute('data-mood', mood!)
      await expect(mascot).toHaveAttribute('data-mascot', character!)
      for (const audience of ['her', 'him']) {
        await page.locator('.recipient-radio[value="' + audience + '"]').check()
        await expect(root).toHaveAttribute('data-audience', audience)
        if (mood === 'spring') {
          await expect(root).toHaveAttribute('data-mood', audience === 'him' ? 'defender' : 'spring')
          await expect(root.locator('.landing-category').filter({ hasText: audience === 'him' ? '8 Марта' : '23 Февраля' })).toHaveCount(0)
          await expect(mascot).toHaveAttribute('data-mascot', audience === 'him' ? 'defender' : 'spring')
        }
        palettes.add(await accent())
        const expectedAccent = await root.evaluate(el => {
          const probe = document.createElement('span')
          probe.style.color = 'var(--occasion-accent)'
          el.append(probe)
          const color = getComputedStyle(probe).color
          probe.remove()
          return color
        })
        await expectViewportAccent(page, expectedAccent)
        const footer = root.locator('.legal-footer')
        await expect(page.locator('.legal-footer')).toHaveCount(1)
        await expect(footer).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
        const expectedInk = await root.evaluate(el => {
          const probe = document.createElement('span')
          probe.style.color = 'var(--occasion-ink)'
          el.append(probe)
          const color = getComputedStyle(probe).color
          probe.remove()
          return color
        })
        await expect(footer).toHaveCSS('color', expectedInk)
      }
    }
    expect(palettes.size).toBe(10)
    await expect(page.locator('.landing-title')).toContainText('на Новый год')
    await expect(page.locator('.ambient-layer--page')).toHaveAttribute('data-effect', 'snow')
    await expect(page.locator('.occasion-demo')).toHaveCount(0)
    await page.locator('.landing-action').click()
    await expect(page).toHaveURL(/category=new-year/)
    await expect(page.locator('.occasion-constructor')).toHaveAttribute('data-mood', 'winter')
    await expect(page.locator('.occasion-constructor')).toHaveAttribute('data-audience', 'him')
    await expectViewportAccent(page, 'rgb(67, 56, 202)')
    await expect(page.locator('.occasion-constructor .legal-footer')).toHaveCount(1)
    await expect(page.locator('.legal-footer')).toHaveCSS('color', 'rgb(67, 56, 202)')
    await openMobilePreview(page)
    await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
    await expect(page.locator('.invitation-card').first()).toHaveAttribute('data-theme', 'midnight-vivid')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}

test('viewport scrollbar resets to site branding after leaving a themed page', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/february-23')
  await expect(page.locator('.landing-page')).toHaveAttribute('data-mood', 'defender')
  await expectViewportAccent(page, 'rgb(52, 93, 125)')
  await page.locator('.legal-footer a[href="/partners"]').click()
  await expect(page).toHaveURL(/\/partners/)
  await expect.poll(() => page.evaluate(() => document.documentElement.style.getPropertyValue('--page-scrollbar-accent'))).toBe('')
  const brand = await page.evaluate(() => {
    const probe = document.createElement('span')
    probe.style.color = 'var(--site-brand-accent)'
    document.body.append(probe)
    const color = getComputedStyle(probe).color
    probe.remove()
    return color
  })
  await expectViewportAccent(page, brand)
})
