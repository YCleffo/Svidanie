import { expect, test } from '@playwright/test'

test('all effect previews animate by default, pause together and magnetically follow the pointer', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/constructor')
  const editor = page.locator('.ambient-editor')
  const options = editor.locator('.ambient-option')
  await editor.scrollIntoViewIfNeeded()
  const snow = editor.getByRole('button', { name: 'Снег', exact: true })
  await snow.scrollIntoViewIfNeeded()
  const previews = editor.locator('.ambient-sample > .ambient-layer')
  expect(await previews.count()).toBe((await options.count()) - 1)
  await expect(editor.locator('.ambient-sample > span')).toHaveCount(0)
  const layer = snow.locator('.ambient-layer')
  await expect(layer).toHaveAttribute('data-paused', 'false')
  await expect(editor.locator('.ambient-toggle')).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Отключить эффекты', exact: true })).toHaveCount(0)
  await page.evaluate(() => localStorage.setItem('ambient-disabled', '1'))
  await page.reload()
  await expect(layer).toHaveAttribute('data-paused', 'true')
  await expect(layer.locator('.ambient-particle').first()).toHaveCSS('animation-play-state', 'paused')
  await page.evaluate(() => localStorage.removeItem('ambient-disabled'))
  await page.reload()
  await expect(page.locator('.constructor-grid')).toHaveAttribute('aria-busy', 'false')
  // Intersection alone is not enough when the sticky stage bar obscures the tile.
  await snow.evaluate(el => el.scrollIntoView({ block: 'center', behavior: 'instant' }))
  // Docking shifts the editor. Recenter after the header settles, then let
  // scroll handlers run before moving the mouse without implicit scrolling.
  await expect(page.locator('.occasion-constructor')).toHaveCSS('--constructor-header-height', '0px')
  await expect(layer).toHaveAttribute('data-paused', 'false')
  await page.mouse.move(0, 0)
  await expect(snow).toHaveCSS('translate', 'none')
  const point = await snow.evaluate(async el => {
    el.scrollIntoView({ block: 'center', behavior: 'instant' })
    await new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve())))
    const rect = el.getBoundingClientRect()
    return { x: rect.left + rect.width * .9, y: rect.top + rect.height * .5 }
  })
  expect(await snow.evaluate((el, { x, y }) => el.contains(document.elementFromPoint(x, y)), point)).toBe(true)
  await page.mouse.move(point.x, point.y)
  await expect.poll(() => snow.evaluate(el => parseFloat(getComputedStyle(el).translate) || 0)).toBeGreaterThan(.25)
  const move = await snow.evaluate(el => parseFloat(getComputedStyle(el).translate))
  expect(move).toBeLessThanOrEqual(1.5)
  // Once the motion settles, the hint must be released while the hover stays active.
  await expect.poll(() => snow.evaluate(el => el.style.willChange)).not.toContain('translate')
  expect(await options.evaluateAll(elements => {
    const boxes = elements.map(el => el.getBoundingClientRect())
    return boxes.some((a, i) => boxes.slice(i + 1).some(b => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top))
  })).toBe(false)
  await page.mouse.move(0, 0)
  await expect(snow).toHaveCSS('translate', 'none')
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(layer).toBeHidden()
})
