import { expect, test } from '@playwright/test'
import { openMobilePreview } from './helpers/mobile-preview'

const publicRoutes = ['/', '/constructor', '/date', '/birthday', '/march-8', '/partners', '/account', '/support', '/privacy', '/offer', '/consent', '/cookies', '/ui', '/admin/login']
const clientDataRoutes = new Set(['/constructor', '/account', '/support', '/privacy', '/offer', '/consent', '/cookies'])
const reviewRoutes = new Set(['/', '/date', '/birthday', '/march-8'])

for (const width of [320, 360, 375, 390, 430, 768, 1024, 1440, 1920, 2560]) {
  test('public pages fit viewport at ' + width + 'px', async ({ page }) => {
    test.setTimeout(60_000)
    await page.setViewportSize({ width, height: width < 500 ? 640 : 900 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    const errors: string[] = []
    page.on('pageerror', error => errors.push(error.message))
    for (const path of publicRoutes) {
      const reviews = reviewRoutes.has(path) ? page.waitForResponse(response => new URL(response.url()).pathname === '/api/reviews') : undefined
      const response = await page.goto(path, { waitUntil: 'domcontentloaded' })
      expect(response?.ok(), path).toBe(true)
      // Let client-side API reads settle before leaving the document.
      if (reviews) await (await reviews).finished()
      if (clientDataRoutes.has(path)) await page.waitForLoadState('networkidle')
      await page.evaluate(() => document.fonts.ready)
      expect(await page.evaluate(() => document.documentElement.scrollWidth), path).toBeLessThanOrEqual(width)
      const outside = await page.locator('main :is(button,input,textarea,select,a),header a,footer a').evaluateAll(elements => elements.filter(el => {
        const r = el.getBoundingClientRect()
        return r.width > 0 && r.height > 0 && !el.closest('[inert]') && getComputedStyle(el).visibility !== 'hidden'
          && (r.left < -2 || r.right > document.documentElement.clientWidth + 2)
      }).map(el => el.textContent?.trim().slice(0, 60) || el.tagName))
      expect(outside, path).toEqual([])
    }
    expect(errors).toEqual([])
  })
}

for (const [width, height] of [[320, 568], [360, 360], [390, 300]] as const) {
  test('full length greeting fits scrollable preview at ' + width + 'x' + height, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/constructor')
    await page.getByRole('button', { name: 'Далее', exact: true }).click()
    await page.getByLabel('Имя получателя').fill('Ж'.repeat(40))
    await page.getByLabel('Послание', { exact: true }).fill('Ж'.repeat(240))
    await page.getByRole('button', { name: 'Далее', exact: true }).click()
    await openMobilePreview(page)
    const sheet = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
    const header = sheet.locator('.live-preview-heading')
    const body = sheet.locator('.live-preview-body')
    const scroller = sheet.locator('.phone-content')
    await expect(sheet.getByRole('radio', { name: 'Сценарий', exact: true })).toBeChecked()
    await sheet.getByRole('radio', { name: 'Открытка', exact: true }).check()
    const card = sheet.locator('.invitation-card')
    await expect(card).toBeVisible()
    await expect(card.locator('.preview-message')).toHaveText('Ж'.repeat(240))
    await expect.poll(() => card.evaluate(el => {
      const outer = el.getBoundingClientRect()
      const content = [...el.children].filter(child => getComputedStyle(child).position !== 'absolute')
      return content.every(child => {
        const r = child.getBoundingClientRect()
        return r.top >= outer.top - 1 && r.bottom <= outer.bottom + 1
      })
    })).toBe(true)
    await expect.poll(() => card.locator('.envelope').evaluate(el => parseFloat(getComputedStyle(el).height))).toBeCloseTo(128, 0)
    const initial = (await header.boundingBox())!
    expect(initial.height).toBe(53)
    const close = sheet.getByRole('button', { name: 'Вернуться к редактированию' })
    expect((await close.boundingBox())!.width).toBeGreaterThanOrEqual(44)
    await expect(header.getByRole('button')).toHaveCount(1)
    await expect(header.getByRole('button', { name: 'Отключить эффекты' })).toHaveCount(0)
    expect(await header.evaluate(el => el.scrollWidth <= el.clientWidth + 1)).toBe(true)
    const phoneScroll = await scroller.evaluate(el => ({
      overflow: el.scrollHeight - el.clientHeight,
      fits: el.querySelector('.preview-message')!.getBoundingClientRect().bottom <= el.getBoundingClientRect().bottom + 1,
    }))
    if (phoneScroll.overflow > 1) {
      await scroller.evaluate(el => { el.scrollTop = el.scrollHeight })
      await expect.poll(() => scroller.evaluate(el => el.scrollTop)).toBeGreaterThan(0)
      await expect.poll(() => scroller.evaluate(el => {
        const text = el.querySelector('.preview-message')!.getBoundingClientRect()
        return text.bottom <= el.getBoundingClientRect().bottom + 1
      })).toBe(true)
    } else {
      expect(phoneScroll.fits).toBe(true)
    }
    expect((await header.boundingBox())!.y).toBeCloseTo(initial.y, 1)
    await body.evaluate(el => { el.scrollTop = el.scrollHeight })
    await expect.poll(() => body.evaluate(el => el.scrollTop)).toBeGreaterThan(0)
    await close.click()
    await expect(sheet).toBeHidden()
  })
}

test('cookie consent stays inside a short viewport and both choices are reachable', async ({ page, context }) => {
  await context.clearCookies()
  await page.setViewportSize({ width: 320, height: 180 })
  await page.goto('/')
  const notice = page.locator('.cookie-notice')
  await expect(notice).toBeVisible()
  const bounds = (await notice.boundingBox())!
  expect(bounds.y).toBeGreaterThanOrEqual(0)
  expect(bounds.y + bounds.height).toBeLessThanOrEqual(180)
  const essential = notice.getByRole('button', { name: 'Только необходимые' })
  const optional = notice.getByRole('button', { name: 'Разрешить настройки' })
  expect((await essential.boundingBox())!.height).toBeGreaterThanOrEqual(44)
  expect((await optional.boundingBox())!.height).toBeGreaterThanOrEqual(44)
  await essential.click()
  await expect(notice).toHaveCount(0)
})

test('navigation and footer targets are comfortably tappable at 320px', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 })
  await page.goto('/account')
  for (const target of await page.locator('.header-action,.back-link,.legal-footer nav a,.legal-footer nav button').all()) {
    if (await target.isVisible()) {
      const height = (await target.boundingBox())!.height
      expect(Math.round(height * 1000) / 1000).toBeGreaterThanOrEqual(44)
    }
  }
  const width = await page.evaluate(() => ({
    viewport: window.innerWidth,
    content: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }))
  expect(width.viewport).toBe(320)
  expect(width.scroll).toBe(width.content)
})
