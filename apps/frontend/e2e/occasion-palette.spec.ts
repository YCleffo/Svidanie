import { openMobilePreview } from './helpers/mobile-preview'
import { expect, test } from '@playwright/test'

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
      ['8 марта', 'spring', 'spring'],
      ['Новый год', 'winter', 'winter'],
    ]) {
      await page.locator('.landing-category').filter({ hasText: label }).click()
      await expect(root).toHaveAttribute('data-mood', mood!)
      await expect(mascot).toHaveAttribute('data-mascot', character!)
      for (const audience of ['her', 'him']) {
        await page.locator('.recipient-radio[value="' + audience + '"]').check()
        await expect(root).toHaveAttribute('data-audience', audience)
        palettes.add(await accent())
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
    expect(palettes.size).toBe(8)
    await expect(page.locator('.landing-title')).toContainText('на Новый год')
    await expect(page.locator('.ambient-layer--page')).toHaveAttribute('data-effect', 'snow')
    await expect(page.locator('.occasion-demo')).toHaveCount(0)
    await page.locator('.landing-action').click()
    await expect(page).toHaveURL(/category=new-year/)
    await expect(page.locator('.occasion-constructor')).toHaveAttribute('data-mood', 'winter')
    await expect(page.locator('.occasion-constructor')).toHaveAttribute('data-audience', 'him')
    await expect(page.locator('.occasion-constructor .legal-footer')).toHaveCount(1)
    await expect(page.locator('.legal-footer')).toHaveCSS('color', 'rgb(52, 89, 125)')
    await openMobilePreview(page)
    await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
    await expect(page.locator('.invitation-card').first()).toHaveAttribute('data-theme', 'midnight')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}