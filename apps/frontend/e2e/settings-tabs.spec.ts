import { expect, test } from '@playwright/test'

for (const width of [320, 1280]) {
  test('background settings use compact presets and styled native selects at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/constructor')
    const editor = page.locator('.ambient-editor')
    await page.getByRole('button', { name: 'Снег', exact: true }).click()
    await expect(editor.getByRole('slider')).toHaveCount(0)
    for (const [group, label] of [['Интенсивность', 'Много'], ['Скорость', 'Быстро'], ['Непрозрачность', 'Ярко']]) {
      const button = editor.getByRole('group', { name: group }).getByRole('radio', { name: label })
      await button.check()
      await expect(button).toBeChecked()
    }
    const select = editor.getByRole('combobox', { name: 'Палитра' })
    await select.selectOption('cool')
    await expect(select).toHaveValue('cool')
    const styled = await select.evaluate(el => CSS.supports('appearance', 'base-select') ? getComputedStyle(el, '::picker(select)').borderRadius : getComputedStyle(el).appearance)
    expect(['14px', 'none']).toContain(styled)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
for (const width of [320, 1280]) {
  test('shared three-option capsule moves while the track stays still at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/constructor')
    await page.getByRole('button', { name: 'Снег', exact: true }).click()
    const track = page.getByRole('group', { name: 'Скорость' })
    const capsule = track.locator('.segmented-capsule')
    await track.scrollIntoViewIfNeeded()
    await track.getByRole('radio', { name: 'Медленно' }).check()
    await page.mouse.move(0, 0)
    await expect(capsule).toHaveCSS('translate', 'none')
    const before = (await track.boundingBox())!
    const start = (await capsule.boundingBox())!
    await page.mouse.move(start.x + start.width * .9, start.y + start.height * .5)
    await expect.poll(() => capsule.evaluate(el => parseFloat(getComputedStyle(el).translate) || 0)).toBeGreaterThan(.2)
    await track.getByRole('radio', { name: 'Быстро' }).check()
    await page.mouse.move(0, 0)
    await expect(capsule).toHaveCSS('translate', 'none')
    await expect.poll(async () => (await capsule.boundingBox())!.x - start.x).toBeGreaterThan(start.width)
    expect((await track.boundingBox())!.x).toBeCloseTo(before.x, 1)
    await expect(track).toHaveCSS('translate', 'none')
    await expect(capsule).toHaveCSS('transition-duration', '0.32s')
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await expect(capsule).toHaveCSS('transition-duration', '0s')
  })
}