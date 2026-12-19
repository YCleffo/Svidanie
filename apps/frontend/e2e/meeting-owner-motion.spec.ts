import { expect, test } from '@playwright/test'

for (const width of [390, 1280]) {
  test('meeting owner uses the shared sliding and magnetic capsule at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await page.goto('/constructor?category=meeting')
    await page.getByRole('button', { name: 'Далее', exact: true }).click()
    const groups = page.locator('.meeting-plan .base-segmented.base-segmented--compact')
    await expect(groups).toHaveCount(6)
    const track = page.getByRole('radiogroup', { name: 'Кто выбирает: Дата' })
    const capsule = track.locator('.segmented-capsule')
    const selected = track.locator('label[data-selected="true"]')
    await track.evaluate(el => el.scrollIntoView({ block: 'center', behavior: 'instant' }))
    // Центрирование, а не scrollIntoViewIfNeeded: фиксированная мобильная навигация
    // перекрывала бы низ вьюпорта, и наведение попадало не в сегмент, а в её кнопки.
    await page.waitForTimeout(300)
    await expect(capsule).toHaveCSS('transition-duration', '0.32s')
    const start = (await capsule.boundingBox())!
    const before = (await track.boundingBox())!
    const target = (await selected.boundingBox())!
    // Late scroll-reset (layout shift, scroll anchoring) may wipe the activation:
    // re-hover a few times, then assert once — the assertion itself stays strict.
    let moved = false
    for (let attempt = 0; attempt < 3 && !moved; attempt++) {
      await selected.hover({ position: { x: target.width * .9, y: target.height * .5 } })
      try {
        await expect
          .poll(() => capsule.evaluate(el => parseFloat(getComputedStyle(el).translate) || 0), { timeout: 900 })
          .toBeGreaterThan(.2)
        moved = true
      } catch {
        moved = false
      }
    }
    await expect.poll(() => capsule.evaluate(el => parseFloat(getComputedStyle(el).translate) || 0)).toBeGreaterThan(.2)
    await track.getByRole('radio', { name: 'Я', exact: true }).check()
    await page.mouse.move(0, 0)
    await expect.poll(async () => start.x - (await capsule.boundingBox())!.x).toBeGreaterThan(start.width)
    expect((await track.boundingBox())!.x).toBeCloseTo(before.x, 1)
    await expect(track).toHaveCSS('translate', 'none')
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await expect(capsule).toHaveCSS('transition-duration', '0s')
  })
}

for (const width of [320, 390, 768, 1280]) {
  test('all meeting owner tabs fill the row beneath their heading at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/constructor?category=meeting')
    await page.getByRole('button', { name: 'Далее', exact: true }).click()
    const rows = page.locator('.meeting-plan .meeting-heading')
    await expect(rows).toHaveCount(6)
    for (const row of await rows.all()) {
      const layout = await row.evaluate(el => {
        const heading = el.getBoundingClientRect()
        const title = el.querySelector('strong')!.getBoundingClientRect()
        const track = el.querySelector('.meeting-owner')!.getBoundingClientRect()
        return { headingWidth: heading.width, trackWidth: track.width, titleBottom: title.bottom, trackTop: track.top, titleLeft: title.left, trackLeft: track.left, labelsFit: Array.from(el.querySelectorAll('.meeting-owner label')).every(label => label.scrollWidth <= label.clientWidth) }
      })
      expect(layout.trackWidth).toBeCloseTo(layout.headingWidth, 0)
      expect(layout.trackLeft).toBeCloseTo(layout.titleLeft, 0)
      expect(layout.trackTop - layout.titleBottom).toBeCloseTo(8, 0)
      expect(layout.labelsFit).toBe(true)
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
