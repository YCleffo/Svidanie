import { expect, test } from '@playwright/test'

test('decorations cannot be selected or dragged but ordinary text can', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/march-8')
  const emoji = page.locator('.step-art > span').first()
  await expect(emoji).toHaveCSS('user-select', 'none')
  await expect(page.locator('.step-art svg').first()).toHaveCSS('user-select', 'none')
  await expect(page.locator('.cta-mascot')).toHaveCSS('user-select', 'none')
  await expect(page.locator('.brand-icon')).toHaveCSS('user-select', 'none')
  const text = page.locator('.landing-lead')
  expect(await text.evaluate(el => getComputedStyle(el).userSelect)).not.toBe('none')
  const bounds = (await emoji.boundingBox())!
  await emoji.scrollIntoViewIfNeeded()
  const visible = (await emoji.boundingBox())!
  expect(bounds.width).toBeGreaterThan(0)
  await page.mouse.move(visible.x + 2, visible.y + visible.height / 2)
  await page.mouse.down()
  await page.mouse.move(visible.x + visible.width - 2, visible.y + visible.height / 2, { steps: 12 })
  await page.mouse.up()
  expect(await page.evaluate(() => window.getSelection()?.toString() ?? '')).toBe('')
  await expect.poll(() => page.evaluate(() => {
    const image = document.createElement('img')
    document.body.append(image)
    const cancelled = !image.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true }))
    image.remove()
    return cancelled
  })).toBe(true)
  expect(await page.evaluate(() => {
    const image = document.createElement('img')
    image.draggable = true
    document.body.append(image)
    const allowed = image.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true }))
    image.remove()
    return allowed
  })).toBe(true)
  await page.locator('.landing-action').click()
  await expect(page).toHaveURL(/constructor/)
})