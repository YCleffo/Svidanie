import { goToPreference } from './meeting-time'
import { expect, test } from '@playwright/test'
import { openMobilePreview } from './helpers/mobile-preview'

test.describe('mobile preview sheet header and drag', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })
  test('header stays compact and stationary; only downward header swipe dismisses', async ({ page, context }) => {
    await page.goto('/constructor?category=meeting')
    await openMobilePreview(page)
    const sheet = page.getByRole('dialog', { name: 'Живой предпросмотр' })
    const header = sheet.locator('.live-preview-heading')
    const body = sheet.locator('.live-preview-body')
    await expect(header).toHaveCSS('height', '53px')
    await expect(header).toHaveCSS('border-bottom-width', '1px')
    await expect(sheet.locator('.mobile-preview-handle')).toBeVisible()
    await sheet.getByRole('button', { name: 'Открыть', exact: true }).tap()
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
    await sheet.evaluate((el: HTMLDialogElement) => {
      el.addEventListener('pointerup', () => {
        const samples: { top: number, opacity: number, open: boolean }[] = []
        function sample() {
          samples.push({ top: el.getBoundingClientRect().top, opacity: Number(getComputedStyle(el, '::backdrop').opacity), open: el.open })
          if (el.open) requestAnimationFrame(sample)
          else el.dataset.exitSamples = JSON.stringify(samples)
        }
        requestAnimationFrame(sample)
      }, { once: true })
    })
    await swipe(150)
    await expect(sheet).toBeHidden()
    const dialog = page.locator('#mobile-preview-dialog')
    await expect(dialog).toHaveAttribute('data-exit-samples', /.+/)
    const samples = JSON.parse((await dialog.getAttribute('data-exit-samples'))!) as { top: number, opacity: number, open: boolean }[]
    const moving = samples.filter(sample => sample.open)
    expect(moving.length).toBeGreaterThan(3)
    expect(moving.some(sample => sample.top > initial.y + 180 && sample.top < 800)).toBe(true)
    expect(moving.some(sample => sample.opacity > 0 && sample.opacity < .8)).toBe(true)
    expect(moving.at(-1)!.top).toBeGreaterThan(800)
    expect(samples.at(-1)!.open).toBe(false)
    await expect(page.getByRole('button', { name: 'Предпросмотр', exact: true })).toBeFocused()
    await openMobilePreview(page)
    await expect(sheet.locator('.recipient-stage')).toHaveAttribute('data-step', 'preferences')
    await session.detach()
  })
})
