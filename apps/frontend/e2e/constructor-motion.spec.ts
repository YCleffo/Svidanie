import { expect, test } from '@playwright/test'

test('desktop wizard navigation sticks within the editor and recipient tabs fill it', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 650 })
  await page.goto('/constructor')
  const editor = page.locator('#constructor-editor')
  const toolbar = editor.getByRole('group', { name: 'Навигация конструктора' })
  const tabs = editor.getByRole('group', { name: 'Для кого открытка?' })
  await expect(tabs).toBeVisible()
  expect(await tabs.evaluate(el => Math.abs(el.getBoundingClientRect().width - el.parentElement!.getBoundingClientRect().width))).toBeLessThan(1)
  await expect(page.getByRole('button', { name: 'Отключить эффекты' })).toHaveCount(0)
  await expect(toolbar).toHaveCSS('position', 'sticky')
  await expect(toolbar).toHaveCSS('border-top-width', '0px')
  for (const top of [0, 250]) {
    await page.evaluate(y => window.scrollTo({ top: y, behavior: 'instant' }), top)
    await expect.poll(() => toolbar.evaluate(el => Math.abs(el.getBoundingClientRect().bottom - innerHeight))).toBeLessThanOrEqual(1)
  }
  await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }))
  await expect.poll(() => toolbar.evaluate((el) => {
    const container = el.closest('#constructor-editor')!
    return el.getBoundingClientRect().bottom - container.getBoundingClientRect().bottom
  })).toBeLessThanOrEqual(0)
  await toolbar.getByRole('button', { name: 'Далее', exact: true }).click()
  await expect(editor.getByLabel('Имя получателя')).toBeVisible()
})

test('compact constructor controls stay separated and native preview scroll chains to the page', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 700 })
  await page.goto('/constructor')
  await page.evaluate(() => document.fonts.ready)
  const controls = page.locator('.option-button, .theme-button, .template-style')
  await expect(controls.first()).toBeVisible()
  for (const selector of ['.option-button', '.theme-button', '.template-style']) {
    const items = page.locator(selector)
    if (await items.count() < 2) continue
    const item = items.nth(1)
    await item.scrollIntoViewIfNeeded()
    await page.mouse.move(0, 0)
    await expect(item).toHaveCSS('translate', 'none')
    const rect = (await item.boundingBox())!
    await page.mouse.move(rect.x + rect.width * .08, rect.y + rect.height * .12)
    await expect.poll(() => item.evaluate(el => Math.abs(parseFloat(getComputedStyle(el).translate) || 0))).toBeGreaterThan(.3)
    const movement = await item.evaluate(el => getComputedStyle(el).translate.split(' ').map(parseFloat))
    expect(Math.abs(movement[0]!)).toBeLessThanOrEqual(1.5)
    expect(Math.abs(movement[1]!)).toBeLessThanOrEqual(1.5)
    expect(await items.evaluateAll(els => {
      const boxes = els.map(el => el.getBoundingClientRect())
      return boxes.some((a, i) => boxes.slice(i + 1).some(b =>
        a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top))
    })).toBe(false)
  }
  await page.mouse.move(0, 0)
  await page.evaluate(() => scrollTo(0, 0))
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
  await page.evaluate(() => scrollTo(0, 0))
  const panel = page.locator('#recipient-preview')
  const body = panel.locator('.live-preview-body')
  await expect(body).toHaveCSS('overflow-y', 'auto')
  await expect(panel.locator('.invitation-card')).toHaveCSS('pointer-events', 'none')
  await panel.scrollIntoViewIfNeeded()
  // Native wheel scrolls the page when the preview fits, and scrolls the inner body when it overflows.
  await page.evaluate(() => {
    const editor = document.querySelector('#constructor-editor') as HTMLElement
    editor.style.minHeight = '2400px'
  })
  await page.setViewportSize({ width: 1280, height: 1200 })
  await page.evaluate(() => {
    const grid = document.querySelector('.constructor-grid')!
    window.scrollTo({ top: grid.getBoundingClientRect().top + scrollY - 18, behavior: 'instant' })
  })
  await expect(body).toHaveCSS('overscroll-behavior-y', 'auto')
  await expect.poll(() => body.evaluate(el => el.scrollHeight - el.clientHeight)).toBeLessThanOrEqual(1)
  const previewControls = panel.getByRole('group', { name: 'Режим предпросмотра' })
  await previewControls.hover()
  const before = await page.evaluate(() => scrollY)
  await page.mouse.wheel(0, 180)
  await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(before + 50)
  await body.evaluate(el => {
    const spacer = document.createElement('div')
    spacer.style.height = '1600px'
    el.append(spacer)
  })
  await expect.poll(() => body.evaluate(el => el.scrollHeight - el.clientHeight)).toBeGreaterThan(300)
  await previewControls.hover()
  const oldScroll = await page.evaluate(() => scrollY)
  await page.mouse.wheel(0, 180)
  await expect.poll(() => body.evaluate(el => el.scrollTop)).toBeGreaterThan(50)
  expect(await page.evaluate(() => scrollY)).toBe(oldScroll)
})
test('desktop preview fits below its current top and scrollbar follows the theme', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/constructor?category=meeting')
  const panel = page.locator('#recipient-preview')
  const body = panel.locator('.live-preview-body')
  await expect(panel).toBeVisible()
  await body.evaluate(el => { const spacer = document.createElement('div'); spacer.style.height = '1200px'; el.append(spacer) })
  const bottomGap = () => panel.evaluate(el => Math.abs(innerHeight - el.getBoundingClientRect().bottom - 18))
  await expect.poll(bottomGap).toBeLessThan(2)
  const expandedHeight = (await panel.boundingBox())!.height
  await page.locator('#constructor-editor').getByRole('button', { name: 'Далее' }).click()
  // Scrolling hides the header: the preview grows into the freed 116px and still fits the viewport.
  await page.evaluate(() => window.scrollTo({ top: 320, behavior: 'instant' }))
  await expect.poll(async () => Math.abs((await panel.boundingBox())!.height - expandedHeight - 116)).toBeLessThan(1)
  await expect.poll(bottomGap).toBeLessThan(2)
  await expect.poll(() => panel.evaluate(el => {
    const barBottom = document.querySelector('.constructor-progress')!.getBoundingClientRect().bottom
    return el.getBoundingClientRect().top - barBottom
  })).toBeGreaterThanOrEqual(9)
  await body.evaluate(el => { el.scrollTop = el.scrollHeight })
  await expect.poll(() => body.evaluate(el => Math.abs(el.scrollHeight - el.clientHeight - el.scrollTop))).toBeLessThan(2)
  // Returning to the top expands the header and the preview shrinks back to its expanded height.
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }))
  await expect.poll(async () => Math.abs((await panel.boundingBox())!.height - expandedHeight)).toBeLessThan(1)
  const scrollbar = await body.evaluate(el => ({
    width: getComputedStyle(el, '::-webkit-scrollbar').width,
    rootWidth: getComputedStyle(document.documentElement, '::-webkit-scrollbar').width,
    track: getComputedStyle(el, '::-webkit-scrollbar-track').backgroundColor,
    trackBorder: getComputedStyle(el, '::-webkit-scrollbar-track').borderTopWidth,
    thumb: getComputedStyle(el, '::-webkit-scrollbar-thumb').backgroundColor,
    gap: getComputedStyle(el, '::-webkit-scrollbar-thumb').borderTopWidth,
    clip: getComputedStyle(el, '::-webkit-scrollbar-thumb').backgroundClip,
    buttons: getComputedStyle(el, '::-webkit-scrollbar-button').display,
  }))
  expect(scrollbar).toMatchObject({ width: '10px', rootWidth: '10px', track: 'rgba(0, 0, 0, 0)', trackBorder: '0px', gap: '3px', clip: 'padding-box', buttons: 'none' })
  await panel.evaluate(el => el.setAttribute('data-theme', 'midnight'))
  await expect.poll(() => body.evaluate(el => getComputedStyle(el, '::-webkit-scrollbar-thumb').backgroundColor)).not.toBe(scrollbar.thumb)
})
