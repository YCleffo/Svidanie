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
  const host = page.locator('.landing-card-host')
  const card = page.locator('.landing-card-wrap')
  const box = (await host.boundingBox())!
  await page.mouse.move(box.x + box.width * .9, box.y + box.height * .7)
  await expect.poll(async () => (await card.boundingBox())!.x - box.x).toBeGreaterThan(2)
  await expect(card).toHaveCSS('transform', 'none')
  await expect(host).toHaveCSS('translate', 'none')
  expect((await host.boundingBox())!.x).toBeCloseTo(box.x, 3)
  // Pixel alignment may merge adjacent resting targets. Interior movement
  // must remain bounded, and the far interior must move further than the near interior.
  const read = () => card.evaluate(el => Number.parseFloat(getComputedStyle(el).translate) || 0)
  const positions: number[] = []
  for (const [fraction, low, high] of [[.65, 1, 3.5], [.8, 3, 5.1], [.92, 4.1, 5.1]] as const) {
    await page.mouse.move(box.x + box.width * fraction, box.y + box.height * .5)
    await expect.poll(read).toBeGreaterThan(low)
    await expect.poll(() => card.evaluate(el => {
      const physical = el.getBoundingClientRect().x * window.devicePixelRatio
      return Math.abs(physical - Math.round(physical))
    })).toBeLessThan(.015)
    await expect.poll(read).toBeLessThan(high)
    positions.push(await read())
  }
  expect(positions[2]! - positions[0]!).toBeGreaterThan(1)
  await page.mouse.move(box.x + box.width - 1, box.y + box.height * .5)
  await expect.poll(read).toBeLessThan(.55)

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

for (const deviceScaleFactor of [1, 1.25, 2]) {
  test('magnetic motion settles on device pixels at DPR ' + deviceScaleFactor, async ({ browser, baseURL }) => {
    const context = await browser.newContext({
      baseURL, viewport: { width: 1440, height: 900 }, deviceScaleFactor,
      storageState: { cookies: [{ name: 'loventra_cookie_choice_v1', value: 'essential', domain: new URL(baseURL!).hostname, path: '/', expires: -1, httpOnly: false, secure: false, sameSite: 'Lax' }], origins: [] },
    })
    try {
      const page = await context.newPage()
      await page.goto('/')
      await page.evaluate(() => document.fonts.ready)
      const host = page.locator('.landing-cta-wrap')
      const face = page.locator('.landing-cta-motion')
      await expect(face).toBeVisible()
      const box = (await host.boundingBox())!
      const origin = (await face.boundingBox())!
      const sample = await face.evaluate(async (el, { x, y }) => {
        const read = () => {
          const r = el.getBoundingClientRect()
          return { x: r.x, y: r.y }
        }
        const frames = [read()]
        el.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, pointerType: 'mouse', clientX: x, clientY: y }))
        for (let i = 0; i < 12; i++) {
          await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
          frames.push(read())
        }
        return frames
      }, { x: box.x + box.width * .76, y: box.y + box.height * .65 })
      expect(sample.some(value => {
        const physical = value.x * deviceScaleFactor
        return Math.abs(physical - Math.round(physical)) > .04
      })).toBe(true)
      expect(sample.at(-1)!.x - origin.x).toBeGreaterThan(1)
      const aligned = () => face.evaluate(el => {
        const r = el.getBoundingClientRect()
        const dpr = window.devicePixelRatio
        return Math.max(...[r.x, r.y].map(v => Math.abs(v * dpr - Math.round(v * dpr))))
      })
      await expect.poll(aligned).toBeLessThan(.015)
      const settled = (await face.boundingBox())!
      await page.waitForTimeout(180)
      expect((await face.boundingBox())!.x).toBeCloseTo(settled.x, 2)
      expect((await face.boundingBox())!.y).toBeCloseTo(settled.y, 2)
      expect((await host.boundingBox())!.x).toBeCloseTo(box.x, 3)
      await page.mouse.move(0, 0)
      await expect(face).toHaveCSS('translate', 'none')
      await expect(face).toHaveCSS('will-change', 'auto')
      expect((await face.boundingBox())!.x).toBeCloseTo(origin.x, 2)
      expect((await face.boundingBox())!.y).toBeCloseTo(origin.y, 2)
    } finally { await context.close() }
  })
}


test('ordinary buttons stay compact and modal buttons stay stationary', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/ui')
  const trigger = page.getByRole('button', { name: 'Открыть окно' })
  await expect(trigger).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  const box = (await trigger.boundingBox())!
  await page.mouse.move(box.x + box.width * .85, box.y + box.height * .7)
  const movement = () => trigger.evaluate(el => getComputedStyle(el).translate.split(' ').map(v => Math.abs(parseFloat(v) || 0)))
  await expect.poll(async () => (await movement())[0]!).toBeGreaterThan(.2)
  expect((await movement()).every(v => v <= 1.5)).toBe(true)
  await trigger.click()
  const dialog = page.getByRole('dialog', { name: 'Пример диалога' })
  const button = dialog.getByRole('button', { name: 'Понятно' })
  await expect(button).toBeVisible()
  await expect.poll(() => dialog.evaluate(el => getComputedStyle(el).transform)).toBe('none')
  const rect = (await button.boundingBox())!
  await page.mouse.move(rect.x + rect.width * .9, rect.y + rect.height * .8)
  await button.evaluate(async () => {
    for (let i = 0; i < 16; i++) await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
  })
  await expect(button).toHaveCSS('translate', 'none')
  expect((await button.boundingBox())!.x).toBeCloseTo(rect.x, 2)
  await button.click()
  await expect(dialog).not.toBeVisible()
})
