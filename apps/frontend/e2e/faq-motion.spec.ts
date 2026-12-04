import { expect, test } from '@playwright/test'

test('FAQ moves as one card without moving its layout or adjacent cards', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.goto('/')
  const host = page.locator('.faq-item').first()
  const motion = host.locator('.faq-motion')
  const next = page.locator('.faq-item').nth(1)
  await host.scrollIntoViewIfNeeded()
  await page.evaluate(() => document.fonts.ready)
  await page.mouse.move(0, 0)
  const box = (await host.boundingBox())!
  const sibling = await next.boundingBox()
  await page.mouse.move(box.x + box.width * .85, box.y + box.height * .6)
  await expect.poll(async () => (await motion.boundingBox())!.x - box.x).toBeGreaterThan(2)
  expect(await host.boundingBox()).toEqual(box)
  expect(await next.boundingBox()).toEqual(sibling)
  await expect(motion).toHaveCSS('transform', 'none')
  await page.mouse.move(0, 0)
  await expect(motion).toHaveCSS('translate', 'none')
  await host.getByRole('button').click()
  await expect(host.getByRole('button')).toHaveAttribute('aria-expanded', 'true')
  await expect(host.locator('.faq-answer p')).toBeVisible()
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(motion).toHaveCSS('translate', 'none')
  await next.getByRole('button').click()
  await expect(next.getByRole('button')).toHaveAttribute('aria-expanded', 'true')
  await expect(host.getByRole('button')).toHaveAttribute('aria-expanded', 'false')
  await expect(next.locator('.faq-motion')).toHaveCSS('translate', 'none')
})

test('FAQ magnetic origin is unchanged by opening the answer and moving between children', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.goto('/')
  const host = page.locator('.faq-item').first()
  const motion = host.locator('.faq-motion')
  const button = host.getByRole('button')
  await host.scrollIntoViewIfNeeded()
  await page.evaluate(() => document.fonts.ready)
  await page.mouse.move(0, 0)
  const box = (await button.boundingBox())!
  const x = box.x + box.width * .8
  const y = box.y + box.height * .8
  const dpr = await page.evaluate(() => window.devicePixelRatio)
  const waitForHorizontalMotion = async () => {
    // Settling must stay inside the 4px travel limit and may stop one device pixel early.
    const displacement = async () => (await motion.boundingBox())!.x - box.x
    await expect.poll(displacement).toBeGreaterThanOrEqual(4 - 1 / dpr - .05)
    expect(await displacement()).toBeLessThanOrEqual(4.05)
  }
  await page.mouse.move(x, y)
  await waitForHorizontalMotion()
  const waitStableY = async () => {
    let prev = Number.NaN
    await expect.poll(async () => {
      const cur = (await motion.boundingBox())!.y - (await host.boundingBox())!.y
      const settled = !Number.isNaN(prev) && Math.abs(cur - prev) < 0.02
      prev = cur
      return settled
    }).toBe(true)
    return (await motion.boundingBox())!.y - (await host.boundingBox())!.y
  }
  const closedY = await waitStableY()
  await button.evaluate(el => (el as HTMLButtonElement).click())
  await expect(button).toHaveAttribute('aria-expanded', 'true')
  let prevHeight = Number.NaN
  await expect.poll(async () => {
    const h = (await host.locator('.faq-answer').boundingBox())!.height
    const settled = !Number.isNaN(prevHeight) && h > 0 && Math.abs(h - prevHeight) < 0.1
    prevHeight = h
    return settled
  }).toBe(true)
  await page.mouse.move(x - 1, y)
  await page.mouse.move(x, y)
  const openY = await waitStableY()
  expect(Math.abs(openY - closedY)).toBeLessThan(.15)
  const answer = (await host.locator('.faq-answer').boundingBox())!
  await page.mouse.move(x, answer.y + 10, { steps: 10 })
  await waitForHorizontalMotion()
  const answerY = await waitStableY()
  expect(answerY).toBeGreaterThan(0)
  expect(answerY).toBeLessThanOrEqual(2)
  await page.mouse.move(x, y, { steps: 10 })
  await expect.poll(async () => Math.abs((await motion.boundingBox())!.y - (await host.boundingBox())!.y - closedY)).toBeLessThan(.15)
})

test('vertical pointer sweep across FAQ cards keeps subpixel motion continuous', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.goto('/')
  const list = page.locator('.faq-list')
  const first = list.locator('.faq-item').first()
  await first.scrollIntoViewIfNeeded()
  await page.evaluate(() => document.fonts.ready)
  await page.mouse.move(0, 0)
  const trace = await list.evaluate(async el => {
    const cards = Array.from(el.querySelectorAll<HTMLElement>('.faq-item')).slice(0, 2)
    const faces = cards.map(card => card.querySelector<HTMLElement>('.faq-motion')!)
    const first = cards[0]!.getBoundingClientRect()
    const second = cards[1]!.getBoundingClientRect()
    const x = first.left + first.width * .75
    const samples: number[][] = []
    const frame = () => new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
    for (let y = first.top; y <= second.bottom; y += 2) {
      const target = document.elementFromPoint(x, y) ?? el
      target.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, pointerType: 'mouse', clientX: x, clientY: y }))
      await frame()
      samples.push(faces.map(face => Number.parseFloat(getComputedStyle(face).translate.split(' ')[1] ?? '0') || 0))
    }
    return samples
  })
  const values = trace.map(sample => sample[0]!)
  expect(new Set(values.map(value => value.toFixed(3))).size).toBeGreaterThan(10)
  expect(values.some(value => Math.abs(value) > .1 && Math.abs(value) < 1)).toBeTruthy()
  for (let i = 1; i < trace.length; i++) {
    expect(Math.abs(trace[i]![0]! - trace[i - 1]![0]!)).toBeLessThan(.55)
    expect(Math.abs(trace[i]![1]! - trace[i - 1]![1]!)).toBeLessThan(.55)
  }
  await page.mouse.move(0, 0)
  await expect(first.locator('.faq-motion')).toHaveCSS('translate', 'none')
})
