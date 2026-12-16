import { finishConstructorReview } from './constructor-preview'
import { closeMobilePreview } from './helpers/mobile-preview'
import { expect, test } from '@playwright/test'

for (const width of [320, 1280]) {
  test('stage bar stays visible during scrolling and leaves room for preview at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 600 })
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await page.goto('/constructor?category=meeting')
    const bar = page.locator('.constructor-progress')
    const home = bar.getByRole('link', { name: 'На главную' })
    const logo = home.locator('.brand-icon')
    const editor = page.locator('#constructor-editor')
    await expect(page.locator('.constructor-grid')).toHaveAttribute('aria-busy', 'false')
    await page.evaluate(() => document.fonts.ready)
    const inset = width === 320 ? 28 : 0
    if (width === 320) {
      await page.addStyleTag({ content: 'html {font-size:140%;--lovrenta-tg-top:28px;}' })
    }
    const expanded = (await logo.boundingBox())!.width
    expect(expanded).toBe(width === 320 ? 96 : 112)
    expect(await logo.evaluate(el => Math.round(el.getBoundingClientRect().left + el.getBoundingClientRect().width / 2))).toBe(width / 2)
    const headerOpacity = () => bar.locator('.constructor-header').evaluate(el => getComputedStyle(el, '::before').opacity)
    await expect.poll(headerOpacity).toBe('1')
    const mascot = bar.locator('.constructor-progress-mascot')
    await expect(mascot).toHaveAttribute('data-paused', 'true')
    expect(await mascot.evaluate(el => el.getAnimations({ subtree: true }).some(animation => animation.playState === 'running'))).toBe(false)

    const shell = page.locator('.constructor-shell')
    const documentHeight = await page.evaluate(() => document.documentElement.scrollHeight)
    const mainHeight = (await shell.boundingBox())!.height
    const compact = width === 320 ? 44 : 52
    async function expectDockedLogoAndBar() {
      await expect.poll(() => bar.evaluate(el => Math.round(el.getBoundingClientRect().top))).toBe(inset)
      await expect.poll(headerOpacity).toBe('0')
      await expect.poll(() => bar.evaluate(el => getComputedStyle(el, '::after').opacity)).toBe('1')
      await expect(home).toBeInViewport()
      const [mark, row, labels] = await Promise.all([logo.boundingBox(), bar.boundingBox(), bar.locator('.step-list').boundingBox()])
      expect(mark!.width).toBeCloseTo(compact, 1)
      expect(mark!.x).toBeCloseTo(row!.x, 0)
      expect(mark!.y + mark!.height / 2).toBeCloseTo(row!.y + row!.height / 2, 0)
      expect(mark!.x + mark!.width).toBeLessThan(labels!.x)
      expect(labels!.x + labels!.width).toBeLessThanOrEqual(width)
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    }

    const frames = await logo.evaluate(async el => {
      const row = el.closest('.constructor-progress')!
      const header = row.querySelector('.constructor-header')!
      window.scrollTo({ top: 480, behavior: 'instant' })
      const deadline = performance.now() + 1000
      while (performance.now() < deadline) {
        await new Promise(resolve => requestAnimationFrame(resolve))
        const animation = el.parentElement?.getAnimations().find(
          (entry): entry is CSSTransition => entry instanceof CSSTransition && entry.transitionProperty === 'scale',
        )
        if (!animation) continue
        const animations = row.getAnimations({ subtree: true }).filter((entry): entry is CSSTransition => entry instanceof CSSTransition)
        const samples = [.1, .2, .4, .6, .8].map(progress => {
          for (const entry of animations) entry.currentTime = Number(entry.effect?.getTiming().duration) * progress
          const box = el.getBoundingClientRect()
          return {
            width: box.width,
            center: box.left + box.width / 2,
            opacity: Number(getComputedStyle(header, '::before').opacity),
            coverTop: row.getBoundingClientRect().top + parseFloat(getComputedStyle(row, '::before').insetBlockStart),
            documentHeight: document.documentElement.scrollHeight,
          }
        })
        for (const entry of animations) entry.finish()
        return samples
      }
      return []
    })
    expect(new Set(frames.map(box => box.width).filter(size => size > compact + 1 && size < expanded - 1)).size).toBeGreaterThan(3)
    expect(frames.every((box, index) => !index || box.width < frames[index - 1]!.width && box.center < frames[index - 1]!.center && box.opacity < frames[index - 1]!.opacity)).toBe(true)
    expect(frames.every(frame => frame.coverTop <= 1)).toBe(true)
    expect(new Set(frames.map(frame => frame.documentHeight))).toEqual(new Set([documentHeight]))
    for (const scroll of [2, 12, 480, 1]) {
      await page.evaluate(y => window.scrollTo(0, y), scroll)
      await expectDockedLogoAndBar()
    }
    await expect.poll(async () => (await shell.boundingBox())!.height).toBe(mainHeight)
    await page.evaluate(() => window.scrollTo(0, 0))
    await expect.poll(async () => (await logo.boundingBox())!.width).toBe(expanded)
    await expect.poll(headerOpacity).toBe('1')
    await page.evaluate(() => window.scrollTo(0, 480))
    await expectDockedLogoAndBar()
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
    await expectDockedLogoAndBar()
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

test('the docked logo stays keyboard-accessible without motion', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 720 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/constructor?category=meeting')
  const bar = page.locator('.constructor-progress')
  const home = page.getByRole('link', { name: 'На главную' })
  await expect(page.locator('.constructor-grid')).toHaveAttribute('aria-busy', 'false')
  await expect(home).toHaveCount(1)
  await page.evaluate(() => window.scrollTo(0, 360))
  await expect.poll(() => bar.evaluate(el => getComputedStyle(el, '::after').opacity)).toBe('1')
  expect(await bar.evaluate(el => el.getAnimations({ subtree: true }).length)).toBe(0)
  await home.focus()
  await expect(home).toBeFocused()
  await home.press('Enter')
  await expect(page).toHaveURL('/')
})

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
    if (width < 760) await expect(page.getByRole('dialog', { name: 'Предпросмотр открытки' })).toBeVisible()
    await expect(page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Сценарий', exact: true })).toBeChecked()
    await verifyStage(2)
    expect(await page.evaluate(() => window.scrollY)).toBeLessThan(oldScroll)
    if (width < 760) await closeMobilePreview(page)
    await back.click()
    await verifyStage(1)
    await expect(editor.getByLabel('Имя получателя')).toHaveValue('Саша')
    await next.click()
    if (width < 760) await expect(page.getByRole('dialog', { name: 'Предпросмотр открытки' })).toBeVisible()
    await expect(page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Сценарий', exact: true })).toBeChecked()
    await verifyStage(2)
    await finishConstructorReview(page)
    const proceed = editor.getByRole('button', { name: 'Далее к оформлению' })
    await proceed.scrollIntoViewIfNeeded()
    const beforeDialog = await page.evaluate(() => scrollY)
    await proceed.click()
    const dialog = page.getByRole('dialog', { name: 'Войти через Telegram' })
    await expect(dialog).toBeVisible()
    await expect(dialog).toContainText('Start')
    await expect(dialog).toContainText('Подтвердить вход')
    await expect(dialog.getByRole('button', { name: 'Войти через Telegram' })).toBeVisible()
    await dialog.getByRole('button', { name: 'Продолжить редактирование' }).click()
    await expect(dialog).toBeHidden()
    await expect(proceed).toBeFocused()
    await expect(steps.locator('[aria-current=step]')).toHaveText(/Предпросмотр/)
    await expect.poll(async () => Math.abs(await page.evaluate(() => scrollY) - beforeDialog)).toBeLessThanOrEqual(2)
  })
}
