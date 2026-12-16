import { openRecipientOpening, openScenarioPreview } from './constructor-preview'
import { goToPreference } from './meeting-time'
import { expect, test } from '@playwright/test'
import { openMobilePreview } from './helpers/mobile-preview'

test.describe('mobile preview sheet header and drag', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })
  test('header stays compact and stationary; only downward header swipe dismisses', async ({ page, context }) => {
    await page.goto('/constructor?category=meeting')
    await openMobilePreview(page)
    const sheet = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
    const header = sheet.locator('.live-preview-heading')
    const body = sheet.locator('.phone-content')
    await expect(header).toHaveCSS('height', '53px')
    await expect(header).toHaveCSS('border-bottom-width', '1px')
    await expect(sheet.locator('.mobile-preview-handle')).toBeVisible()
    await expect(sheet.getByRole('region', { name: 'Готовая открытка' })).toBeVisible()
    await openScenarioPreview(page)
    await openRecipientOpening(sheet)
    await sheet.getByRole('button', { name: 'Продолжить' }).tap()
    await sheet.getByRole('button', { name: 'Да, с удовольствием' }).tap()
    await expect(sheet.locator('.recipient-stage')).toHaveAttribute('data-step', 'preferences')
    await goToPreference(sheet.locator('.recipient-experience'), 'food')
    await expect.poll(() => body.evaluate(el => el.scrollHeight - el.clientHeight)).toBeGreaterThan(0)
    const initial = (await header.boundingBox())!
    await body.evaluate(el => { el.scrollTop = el.scrollHeight })
    await expect.poll(() => body.evaluate(el => el.scrollTop)).toBeGreaterThan(0)
    const after = (await header.boundingBox())!
    expect(after.y).toBeCloseTo(initial.y, 1)
    expect(after.height).toBe(initial.height)
    await expect(sheet).toBeVisible()
    const session = await context.newCDPSession(page)
    const x = initial.x + initial.width / 2
    const y = initial.y + 7
    async function swipe(distance: number) {
      await session.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] })
      for (const fraction of [.25, .5, .75, 1]) {
        await session.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x, y: y + distance * fraction }] })
      }
      await session.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
    }
    await swipe(35)
    await expect(sheet).toBeVisible()
    await expect.poll(async () => (await header.boundingBox())!.y).toBeCloseTo(initial.y, 0)
    // Verify the actual CSS transitions at deterministic timeline positions.
    // The number of requestAnimationFrame callbacks is not a UX contract:
    // a loaded CI runner can render very few frames during a 280ms transition.
    await sheet.evaluate((el: HTMLDialogElement) => {
      el.addEventListener('pointerup', () => {
        queueMicrotask(() => {
          const read = () => ({ top: el.getBoundingClientRect().top, opacity: Number(getComputedStyle(el, '::backdrop').opacity), open: el.open })
          // Flush Vue's closing styles before discovering the CSS transitions.
          read()
          const transitions = el.getAnimations({ subtree: true }).filter((animation): animation is CSSTransition => animation instanceof CSSTransition)
          const translate = transitions.find(animation => animation.transitionProperty === 'translate')
          const opacity = transitions.find(animation => animation.transitionProperty === 'opacity')
          if (!translate || !opacity) {
            el.dataset.exitSamples = JSON.stringify({ missing: transitions.map(animation => animation.transitionProperty) })
            return
          }
          const animations = [translate, opacity]
          const durations = animations.map(animation => Number(animation.effect!.getComputedTiming().duration))
          const times = animations.map(animation => animation.currentTime)
          const samples = []
          try {
            for (const fraction of [0, .25, .5, .95]) {
              animations.forEach((animation, index) => { animation.currentTime = durations[index]! * fraction })
              samples.push(read())
            }
          } finally {
            animations.forEach((animation, index) => { animation.currentTime = times[index]! })
          }
          el.dataset.exitSamples = JSON.stringify({ durations, samples })
        })
      }, { once: true })
    })
    await swipe(150)
    await expect(sheet).toBeHidden()
    const dialog = page.locator('#mobile-preview-dialog')
    await expect(dialog).toHaveAttribute('data-exit-samples', /.+/)
    const result = JSON.parse((await dialog.getAttribute('data-exit-samples'))!) as { durations: number[], samples: { top: number, opacity: number, open: boolean }[] }
    expect(result.durations).toEqual([280, 280])
    const moving = result.samples
    expect(moving).toHaveLength(4)
    expect(moving.every(sample => sample.open)).toBe(true)
    expect(moving[0]!.top).toBeCloseTo(initial.y + 150, 0)
    expect(moving.some(sample => sample.top > initial.y + 180 && sample.top < 800)).toBe(true)
    expect(moving.some(sample => sample.opacity > 0 && sample.opacity < .8)).toBe(true)
    expect(moving.at(-1)!.top).toBeGreaterThan(800)
    expect(moving.at(-1)!.opacity).toBeLessThan(.05)
    expect(await dialog.evaluate((el: HTMLDialogElement) => el.open)).toBe(false)
    await expect(page.getByRole('button', { name: 'Предпросмотр', exact: true })).toBeFocused()
    await openMobilePreview(page)
    await expect(sheet.getByRole('region', { name: 'Готовая открытка' })).toBeVisible()
    await openScenarioPreview(page)
    await expect(sheet.locator('.recipient-stage')).toHaveAttribute('data-step', 'preferences')
    await session.detach()
  })
})
