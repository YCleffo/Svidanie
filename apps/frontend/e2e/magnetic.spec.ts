import { expect, test } from '@playwright/test'

test('magnetic CTA moves with the mascot and returns without scaling or rotation', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  const host = page.locator('.landing-cta-wrap')
  const group = page.locator('.landing-cta-motion')
  const button = page.locator('.landing-action')
  const mascot = page.locator('.cta-mascot')
  await expect(button).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  await page.mouse.move(0, 0)
  const original = await host.boundingBox()
  const startButton = await button.boundingBox()
  const startMascot = await mascot.boundingBox()
  expect(original && startButton && startMascot).toBeTruthy()
  await page.mouse.move(original!.x + original!.width * .85, original!.y + original!.height * .65)
  await expect.poll(async () => (await group.boundingBox())!.x - original!.x).toBeGreaterThan(5)
  await expect.poll(async () => {
    const b = (await button.boundingBox())!, m = (await mascot.boundingBox())!
    return Math.abs((b.x - startButton!.x) - (m.x - startMascot!.x))
  }).toBeLessThan(.1)
  await expect(button).toHaveCSS('transform', 'none')
  await expect(group).toHaveCSS('transform', 'none')
  await expect(button).toHaveCSS('background-image', 'none')
  expect(await button.evaluate(el => getComputedStyle(el, '::before').animationName)).toBe('none')
  await page.mouse.move(0, 0)
  await expect.poll(async () => Math.abs((await group.boundingBox())!.x - original!.x)).toBeLessThan(.15)
  await page.mouse.move(original!.x + original!.width * .85, original!.y + original!.height * .65)
  await expect.poll(async () => (await group.boundingBox())!.x - original!.x).toBeGreaterThan(5)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(group).toHaveCSS('translate', 'none')
  await page.mouse.move(original!.x + original!.width * .9, original!.y + original!.height * .6)
  await expect(group).toHaveCSS('translate', 'none')
  await button.click()
  await expect(page).toHaveURL(/constructor/)
})

test('magnetic preview moves only by translation and motion pause disables hover', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  await page.evaluate(() => document.fonts.ready)
  const card = page.locator('.landing-card-wrap')
  const box = (await card.boundingBox())!
  await page.mouse.move(box.x + box.width * .9, box.y + box.height * .7)
  await expect.poll(async () => (await card.boundingBox())!.x - box.x).toBeGreaterThan(2)
  await expect(card).toHaveCSS('transform', 'none')
  await page.locator('.ambient-toggle').click()
  await expect(card).toHaveCSS('translate', 'none')
  await page.mouse.move(box.x + box.width * .9, box.y + box.height * .7)
  await expect(card).toHaveCSS('translate', 'none')
})

test('touch interactions stay stable', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ baseURL, viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, storageState: { cookies: [], origins: [] } })
  try {
    const page = await context.newPage()
    await page.goto('/')
    await expect(page.locator('.cookie-notice')).toBeVisible()
    await page.locator('.cookie-notice button').first().tap()
    await expect(page.locator('.cookie-notice')).toHaveCount(0)
    await expect(page.locator('.landing-cta-motion')).toHaveCSS('translate', 'none')
    await page.locator('.landing-action').tap()
    await expect(page).toHaveURL(/constructor/)
  } finally { await context.close() }
})

test('magnetic hover eases into motion and out without a first-frame jump', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  await page.evaluate(() => document.fonts.ready)
  const host = page.locator('.landing-cta-wrap')
  const motion = page.locator('.landing-cta-motion')
  const box = (await host.boundingBox())!
  await page.mouse.move(0, 0)
  const sample = async (enter: boolean) => {
    return motion.evaluate(async (el, args) => {
      const read = () => Number.parseFloat(getComputedStyle(el).translate) || 0
      const values = [read()]
      const event = new PointerEvent('pointermove', {
        bubbles: true, pointerType: 'mouse', clientX: args.x, clientY: args.y,
      })
      ;(args.enter ? el : document.body).dispatchEvent(event)
      for (let i = 0; i < 8; i++) {
        await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
        values.push(read())
      }
      return values
    }, { enter, x: enter ? box.x + box.width * .92 : 0, y: enter ? box.y + box.height * .5 : 0 })
  }
  const entering = await sample(true)
  expect(entering[1]).toBeCloseTo(entering[0]!, 2)
  expect(entering.at(-1)!).toBeGreaterThan(entering[0]!)
  await expect.poll(async () => Number.parseFloat(await motion.evaluate(el => getComputedStyle(el).translate))).toBeGreaterThan(5)
  // Let velocity settle so the exit measurement starts from a stationary hover.
  let prevTranslate = Number.NaN
  await expect.poll(async () => {
    const cur = Number.parseFloat(await motion.evaluate(el => getComputedStyle(el).translate))
    const settled = !Number.isNaN(prevTranslate) && Math.abs(cur - prevTranslate) < 0.01
    prevTranslate = cur
    return settled
  }).toBe(true)
  const leaving = await sample(false)
  expect(leaving[1]).toBeCloseTo(leaving[0]!, 2)
  expect(leaving.at(-1)!).toBeLessThan(leaving[0]!)
  await expect(motion).toHaveCSS('translate', 'none')
})
