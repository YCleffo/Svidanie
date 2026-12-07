import { expect, test } from '@playwright/test'

test('button loading preserves dimensions and accessible name', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/ui')
  const button = page.getByRole('button', { name: 'Действие с загрузкой', exact: true })
  const before = (await button.boundingBox())!
  await page.getByRole('switch', { name: 'Состояние загрузки' }).check()
  await expect(button).toBeDisabled()
  await expect(button).toHaveAttribute('aria-busy', 'true')
  await expect(button.locator('.ui-button-spinner')).toBeVisible()
  expect(await button.locator('.ui-button-spinner').evaluate(el => getComputedStyle(el).animationName)).toBe('none')
  const during = (await button.boundingBox())!
  expect(during.width).toBeCloseTo(before.width, 1)
  expect(during.height).toBeCloseTo(before.height, 1)
  await page.getByRole('switch', { name: 'Состояние загрузки' }).uncheck()
  await expect(button).toBeEnabled()
  await expect(button.locator('.ui-button-spinner')).toHaveCount(0)
})

test('fields and switches expose descriptions and disabled states', async ({ page }) => {
  await page.goto('/ui')
  const field = page.getByRole('textbox', { name: 'Текстовое поле', exact: true })
  const invalid = page.getByRole('textbox', { name: 'Поле с ошибкой', exact: true })
  const toggle = page.getByRole('switch', { name: 'Анимация', exact: true })
  await field.fill('Тест')
  await expect(field).toHaveAccessibleDescription('4 / 120 До 120 символов.')
  await expect(invalid).toHaveAttribute('aria-invalid', 'true')
  await expect(invalid).toHaveAccessibleDescription('4 / 120 Пример ошибки валидации.')
  await expect(toggle).toHaveAccessibleDescription('Пример переключателя')
  await page.getByRole('switch', { name: 'Заблокировать элементы' }).check()
  await expect(field).toBeDisabled()
  await expect(invalid).toBeDisabled()
  await expect(toggle).toBeDisabled()
  await expect(page.getByRole('button', { name: 'Действие с загрузкой' })).toBeDisabled()
  await page.getByRole('switch', { name: 'Заблокировать элементы' }).uncheck()
  await expect(field).toBeEnabled()
  await expect(toggle).toBeEnabled()
})

test('segmented control supports keyboard selection and a native disabled group', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 })
  await page.goto('/ui')
  const group = page.getByRole('group', { name: 'Варианты', exact: true })
  const first = group.getByRole('radio', { name: 'Первый' })
  const second = group.getByRole('radio', { name: 'Второй' })
  await expect(first).toBeChecked()
  await expect(first).toBeEnabled()
  await first.focus()
  await page.keyboard.press('ArrowRight')
  await expect(second).toBeChecked()
  await expect(second.locator('..')).toHaveAttribute('data-selected', 'true')
  await expect(first.locator('..')).toHaveAttribute('data-selected', 'false')
  expect(await group.locator('label').evaluateAll(labels => labels.every(el => el.getBoundingClientRect().height >= 44))).toBe(true)
  await page.getByRole('switch', { name: 'Заблокировать элементы' }).check()
  await expect(first).toBeDisabled()
  await expect(second).toBeDisabled()
  await expect(second).toBeChecked()
  await expect(second.locator('..')).toHaveAttribute('data-selected', 'true')
  await page.getByRole('switch', { name: 'Заблокировать элементы' }).uncheck()
  await expect(second).toBeEnabled()
  await expect(second).toBeChecked()
})

test('dialog heading is static, body scrolls and focus is restored', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 300 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/ui')
  const opener = page.getByRole('button', { name: 'Длинное окно', exact: true })
  await opener.click()
  const dialog = page.getByRole('dialog', { name: 'Длинное окно', exact: true })
  const heading = dialog.locator('.dialog-heading')
  const body = dialog.locator('.dialog-body')
  await expect(dialog).toBeVisible()
  await expect.poll(() => body.evaluate(el => el.scrollHeight - el.clientHeight)).toBeGreaterThan(0)
  const before = (await heading.boundingBox())!
  await body.evaluate(el => { el.scrollTop = el.scrollHeight })
  await expect.poll(() => body.evaluate(el => el.scrollTop)).toBeGreaterThan(0)
  expect((await heading.boundingBox())!.y).toBeCloseTo(before.y, 1)
  const close = heading.getByRole('button', { name: 'Закрыть', exact: true })
  await expect(close).toBeInViewport()
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).overflowY)).toBe('hidden')
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(opener).toBeFocused()
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).overflowY)).not.toBe('hidden')
})

test('meeting tabs use the same height as media tabs and remain full width', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 })
  await page.goto('/constructor?category=meeting')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  const tabs = page.locator('.meeting-owner')
  expect(await tabs.count()).toBeGreaterThan(0)
  for (const tab of await tabs.all()) {
    expect(await tab.evaluate(el => Math.abs(el.clientWidth - el.parentElement!.clientWidth))).toBeLessThanOrEqual(1)
    expect(await tab.locator('label').evaluateAll(labels => labels.every(el => el.getBoundingClientRect().height >= 44))).toBe(true)
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
})

test('shared field focus stays inside the border and preserves error contrast', async ({ page }) => {
  await page.goto('/ui')
  const normal = page.getByRole('textbox', { name: 'Текстовое поле', exact: true })
  const invalid = page.getByRole('textbox', { name: 'Поле с ошибкой', exact: true })
  const password = page.getByLabel('Пароль', { exact: true })
  for (const field of [normal, invalid, password]) {
    await field.focus()
    await expect(field).toBeFocused()
    await expect(field).toHaveCSS('outline-style', 'solid')
    await expect(field).toHaveCSS('outline-width', '2px')
    await expect(field).toHaveCSS('outline-offset', '-2px')
    const colors = await field.evaluate(el => {
      const style = getComputedStyle(el)
      return [style.borderTopColor, style.outlineColor]
    })
    expect(colors[0]).toBe(colors[1])
  }
  await invalid.focus()
  await expect(invalid).toHaveCSS('outline-color', 'rgb(139, 37, 53)')
  await page.keyboard.press('Tab')
  await expect(password).toBeFocused()
  await expect(password).toHaveCSS('outline-offset', '-2px')
  await page.goto('/constructor?category=meeting')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  const textarea = page.getByRole('textbox', { name: 'Послание', exact: true })
  await expect(textarea).toBeVisible()
  await textarea.click()
  await expect(textarea).toHaveCSS('outline-offset', '-2px')
  await expect(textarea).toHaveCSS('outline-width', '2px')
})

test('action groups fill each row without horizontal overflow', async ({ page }) => {
  for (const width of [320, 390, 1280]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/ui')
    const group = page.locator('.catalog-actions.ui-action-group')
    await expect(group).toBeVisible()
    expect(await group.evaluate(el => {
      const outer = el.getBoundingClientRect()
      const rows = new Map<number, DOMRect[]>()
      for (const item of el.querySelectorAll('.ui-button')) {
        const rect = item.getBoundingClientRect()
        const y = Math.round(rect.top)
        rows.set(y, [...(rows.get(y) ?? []), rect])
      }
      return [...rows.values()].every(items =>
        Math.abs(Math.min(...items.map(r => r.left)) - outer.left) <= 1 &&
        Math.abs(Math.max(...items.map(r => r.right)) - outer.right) <= 1
      )
    })).toBe(true)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
})
