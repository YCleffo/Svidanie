import { finishConstructorReview } from './constructor-preview'
import { expect, test } from '@playwright/test'

for (const width of [320, 1280]) {
  test('stage bar stays visible during scrolling and leaves room for preview at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 600 })
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await page.goto('/constructor?category=meeting')
    const bar = page.locator('.constructor-progress')
    const header = page.locator('.constructor-header .site-header')
    const editor = page.locator('#constructor-editor')
    await expect(page.locator('.constructor-grid')).toHaveAttribute('aria-busy', 'false')
    const inset = width === 320 ? 28 : 0
    if (width === 320) {
      await page.addStyleTag({ content: 'html {font-size:140%;--lovrenta-tg-top:28px;}' })
    }
    await expect(bar).toBeVisible()
    async function expectPinnedHeaderAndBar() {
      await expect.poll(() => header.evaluate(el => Math.round(el.getBoundingClientRect().top))).toBe(inset)
      await expect.poll(() => bar.evaluate(el => {
        const header = document.querySelector('.constructor-header .site-header')!
        return Math.round(el.getBoundingClientRect().top - header.getBoundingClientRect().bottom)
      })).toBe(0)
      await expect(header.getByRole('link', { name: 'На главную' })).toBeInViewport()
    }
    const logo = header.locator('.brand-icon')
    await expect(header).toHaveCSS('transition-property', 'height')
    const expanded = (await logo.boundingBox())!.width
    expect(expanded).toBe(width === 320 ? 96 : 112)
    const sizes = await logo.evaluate(async el => {
      window.scrollTo(0, 1)
      const deadline = performance.now() + 1000
      while (performance.now() < deadline) {
        await new Promise(resolve => requestAnimationFrame(resolve))
        const transition = el.parentElement?.getAnimations().find(
          (animation): animation is CSSTransition => animation instanceof CSSTransition && animation.transitionProperty === 'transform',
        )
        if (!transition) continue
        const duration = Number(transition.effect?.getTiming().duration)
        const samples = [.1, .2, .4, .6, .8].map(progress => {
          transition.currentTime = duration * progress
          const box = el.getBoundingClientRect()
          return { width: box.width, top: box.top, center: box.left + box.width / 2 }
        })
        transition.finish()
        return samples
      }
      return []
    })
    const compact = width === 320 ? 44 : 52
    expect(new Set(sizes.map(box => box.width).filter(size => size > compact + 1 && size < expanded - 1)).size).toBeGreaterThan(3)
    expect(sizes.every((box, index) => !index || box.width <= sizes[index - 1]!.width)).toBe(true)
    expect(sizes.every(box => Math.abs(box.top - sizes[0]!.top) < 1 && Math.abs(box.center - sizes[0]!.center) < 1)).toBe(true)
    await expect.poll(async () => Math.abs((await logo.boundingBox())!.width - compact)).toBeLessThan(.05)
    for (const scroll of [2, 12, 480, 1]) {
      await page.evaluate(y => window.scrollTo(0, y), scroll)
      await expect.poll(async () => Math.abs((await logo.boundingBox())!.width - compact)).toBeLessThan(.05)
      await expectPinnedHeaderAndBar()
    }
    await page.evaluate(() => window.scrollTo(0, 0))
    await expect.poll(async () => (await logo.boundingBox())!.width).toBe(expanded)
    const shell = page.locator('.constructor-shell')
    const layout = await shell.evaluate(async el => {
      const header = document.querySelector('.constructor-header .site-header')!
      const frames = []
      const deadline = performance.now() + 430
      window.scrollTo(0, 480)
      do {
        frames.push({
          mainHeight: el.getBoundingClientRect().height,
          headerHeight: header.getBoundingClientRect().height,
          documentHeight: document.documentElement.scrollHeight,
        })
        await new Promise(resolve => requestAnimationFrame(resolve))
      } while (performance.now() < deadline)
      return frames
    })
    expect(new Set(layout.map(frame => frame.headerHeight)).size).toBeGreaterThan(2)
    expect(new Set(layout.map(frame => Math.round(frame.mainHeight))).size).toBe(1)
    expect(new Set(layout.map(frame => frame.documentHeight)).size).toBe(1)
    await expect(shell).not.toHaveAttribute('style', /--constructor-pinned-header-height/)
    await expect(logo).toHaveCSS('width', expanded + 'px')
    await expectPinnedHeaderAndBar()
    await expect(bar.locator('[aria-current=step]')).toHaveText('Оформление')
    if (width >= 760) {
      const preview = page.locator('#recipient-preview')
      await expect.poll(() => preview.evaluate(el => {
        const barBottom = document.querySelector('.constructor-progress')!.getBoundingClientRect().bottom
        const box = el.getBoundingClientRect()
        return box.top >= barBottom + 9 && box.top <= barBottom + 12 && box.bottom <= innerHeight - 17
      })).toBe(true)
    }
    await editor.getByRole('button', { name: 'Далее', exact: true }).click()
    await expect(bar.locator('[aria-current=step]')).toHaveText('Послание')
    await expect(editor.locator('.opening-editor legend').first()).toBeInViewport()
    await page.evaluate(() => window.scrollBy(0, 480))
    await expectPinnedHeaderAndBar()
    await expect(bar.locator('[aria-current=step]')).toHaveText('Послание')
    if (width === 320) {
      await page.getByRole('button', { name: 'Предпросмотр', exact: true }).click()
      const dialog = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
      await expect(dialog).toBeVisible()
      await dialog.getByRole('button', { name: 'Вернуться к редактированию' }).click()
      await expect(bar.locator('[aria-current=step]')).toBeInViewport()
    }
  })
}

for (const width of [320, 390, 1280, 1920]) {
  test('wizard navigation returns to the new stage at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await page.route('**/api/identity/me', route => route.fulfill({ status: 401, json: {} }))
    await page.goto('/constructor?category=meeting')
    await page.evaluate(() => document.fonts.ready)
    const editor = page.locator('#constructor-editor')
    const steps = page.locator('.step-list')
    const grid = page.locator('.constructor-grid')
    const next = editor.getByRole('button', { name: 'Далее' })
    const back = editor.getByRole('button', { name: 'Назад' })
    async function verifyStage(index: number) {
      await expect(steps.locator('[aria-current=step]')).toHaveText(new RegExp(['Оформление', 'Послание', 'Предпросмотр'][index]!))
      await expect.poll(async () => steps.evaluate(el => {
        const r = el.getBoundingClientRect()
        return r.top >= 0 && r.bottom < window.innerHeight * .65
      })).toBeTruthy()
      if (width >= 760) {
        await expect.poll(async () => grid.evaluate(el => {
          const left = el.querySelector('#constructor-editor')!.getBoundingClientRect()
          const right = el.querySelector('#recipient-preview')!.getBoundingClientRect()
          return Math.abs(el.getBoundingClientRect().height - Math.max(left.height, right.height))
        })).toBeLessThan(2)
      }
    }
    await next.scrollIntoViewIfNeeded()
    await next.click()
    await verifyStage(1)
    await editor.getByLabel('Имя получателя').fill('Саша')
    await next.scrollIntoViewIfNeeded()
    if (width < 760) await editor.evaluate(el => window.scrollTo(0, el.getBoundingClientRect().bottom + window.scrollY - window.innerHeight + 100))
    const oldScroll = await page.evaluate(() => window.scrollY)
    await next.click()
    await verifyStage(2)
    expect(await page.evaluate(() => window.scrollY)).toBeLessThan(oldScroll)
    await back.click()
    await verifyStage(1)
    await expect(editor.getByLabel('Имя получателя')).toHaveValue('Саша')
    await next.click()
    await verifyStage(2)
    await finishConstructorReview(page)
    const proceed = editor.getByRole('button', { name: 'Далее к оформлению' })
    await proceed.scrollIntoViewIfNeeded()
    const beforeDialog = await page.evaluate(() => scrollY)
    await proceed.click()
    const dialog = page.getByRole('dialog', { name: 'Войти через Telegram' })
    await expect(dialog).toBeVisible()
    await expect(dialog.getByRole('link', { name: 'Войти через Telegram' })).toHaveAttribute('href', '/account')
    await dialog.getByRole('button', { name: 'Продолжить редактирование' }).click()
    await expect(dialog).toBeHidden()
    await expect(proceed).toBeFocused()
    await expect(steps.locator('[aria-current=step]')).toHaveText(/Предпросмотр/)
    await expect.poll(async () => Math.abs(await page.evaluate(() => scrollY) - beforeDialog)).toBeLessThanOrEqual(2)
  })
}
