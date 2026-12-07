import { expect, test } from '@playwright/test'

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
