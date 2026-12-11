import { goToPreference, finishPreferences } from './meeting-time'
import { openMobilePreview } from './helpers/mobile-preview'
import { expect, test, type Locator, type Page } from '@playwright/test'

test.use({ timezoneId: 'UTC' })

async function deferWheelResize(page: Page) {
  await page.addInitScript(() => {
    const Native = window.ResizeObserver
    window.ResizeObserver = class extends Native {
      constructor(callback: ResizeObserverCallback) {
        super((entries, observer) => {
          const target = entries[0]?.target
          if (entries.length !== 1 || !target?.classList.contains('time-wheel')) {
            callback(entries, observer)
            return
          }
          target.addEventListener('release-test-wheel-resize', () => callback(entries, observer), { once: true })
          target.setAttribute('data-test-resize-deferred', 'true')
        })
      }
    }
  })
}

async function selectWheelOption(picker: Locator, group: string, label: string) {
  const wheel = picker.getByRole('group', { name: group, exact: true })
  const option = wheel.getByRole('button', { name: label, exact: true })
  await expect(wheel).toHaveAttribute('data-test-resize-deferred', 'true')
  // Reproduce the ordering in which the first resize reaches an already
  // scrolled wheel, then confirm the real scroll snaps to the selected value.
  await option.evaluate(el => {
    const row = el as HTMLButtonElement
    const track = row.parentElement!
    const first = track.firstElementChild as HTMLButtonElement
    track.scrollTop = row.offsetTop - first.offsetTop
    track.dispatchEvent(new Event('release-test-wheel-resize'))
  })
  await expect(option).toHaveAttribute('aria-pressed', 'true')
}

for (const width of [320, 1280]) {
  test('shared calendar and time controls in recipient and opening editor at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.clock.setFixedTime(new Date('2026-12-20T12:00:00Z'))
    await deferWheelResize(page)
    await page.goto('/constructor?category=meeting')
    await page.getByRole('button', { name: 'Далее' }).click()
    const editor = page.locator('.opening-editor')
    await editor.getByRole('button', { name: 'Открытие по времени' }).click()
    const label = 'Дата и время открытия (местное время)'
    const field = editor.getByLabel(label, { exact: true })
    await editor.getByRole('button', { name: 'Выбрать: ' + label }).click()
    const picker = editor.getByRole('group', { name: 'Выбор: ' + label })
    await expect(picker).toBeVisible()
    await picker.getByRole('button', { name: 'Следующий месяц' }).click()
    const day = picker.locator('[data-day]:not([data-outside="true"])').nth(9)
    const date = (await day.getAttribute('data-day'))!
    await day.click()
    await selectWheelOption(picker, 'Часы', '18 ч')
    await selectWheelOption(picker, 'Минуты', '30 мин')
    await picker.getByRole('button', { name: 'Готово' }).click()
    await expect(field).toHaveValue(date.split('-').reverse().join('.') + ' 18:30')
    await editor.getByRole('button', { name: 'Очистить: ' + label }).click()
    await expect(field).toHaveValue('')
    await editor.getByRole('button', { name: 'Конверт', exact: true }).click()
    await openMobilePreview(page)
    const preview = page.getByRole('region', { name: 'Сценарий получателя' })
    await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
    await preview.getByRole('button', { name: 'Продолжить' }).click()
    await preview.getByRole('button', { name: 'Да, с удовольствием' }).click()
    await expect(preview.locator('input[type=date],input[type=time],input[type=datetime-local]')).toHaveCount(0)
    await preview.getByRole('button', { name: 'Выбрать: Дата', exact: true }).click()
    const calendar = preview.getByRole('group', { name: 'Выбор: Дата' })
    const today = calendar.locator('[data-today=true]')
    const nextDay = await today.evaluate(el => {
      const d = new Date(el.getAttribute('data-day') + 'T00:00:00Z')
      d.setUTCDate(d.getUTCDate() + 1)
      return d.toISOString().slice(0, 10)
    })
    await today.focus()
    await page.keyboard.press('ArrowRight')
    await expect(calendar.locator('[data-day="' + nextDay + '"]')).toBeFocused()
    await page.keyboard.press('Enter')
    await expect(preview.getByLabel('Дата', { exact: true })).toHaveValue(nextDay.split('-').reverse().join('.'))
    await preview.getByRole('button', { name: 'Выбрать: Время', exact: true }).click()
    const time = preview.getByRole('group', { name: 'Выбор: Время' })
    await selectWheelOption(time, 'Часы', '19 ч')
    await selectWheelOption(time, 'Минуты', '45 мин')
    await page.keyboard.press('Escape')
    await expect(time).toHaveCount(0)
    const dateInput = preview.locator('.temporal-input').nth(0)
    const timeInput = preview.locator('.temporal-input').nth(1)
    await expect(dateInput).toHaveAttribute('inputmode', 'numeric')
    await expect(timeInput).toHaveAttribute('inputmode', 'numeric')
    const dateDigits = nextDay.split('-').reverse().join('')
    await dateInput.fill('')
    await dateInput.pressSequentially(dateDigits.slice(0, 3))
    await expect(dateInput).toHaveValue(dateDigits.slice(0, 2) + '.' + dateDigits[2])
    await expect(dateInput).toHaveAttribute('aria-invalid', 'false')
    await dateInput.pressSequentially(dateDigits.slice(3))
    await expect(dateInput).toHaveValue(nextDay.split('-').reverse().join('.'))
    await timeInput.fill('')
    await timeInput.pressSequentially('1945')
    await expect(timeInput).toHaveValue('19:45')
    await timeInput.press('Backspace')
    await expect(timeInput).toHaveValue('19:4')
    await timeInput.pressSequentially('5')
    await expect(preview.getByLabel('Время', { exact: true })).toHaveValue('19:45')
    await preview.getByLabel('Время', { exact: true }).fill('25:99')
    await expect(preview.getByLabel('Время', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    await preview.getByLabel('Время', { exact: true }).fill('19:47')
    await expect(preview.getByLabel('Время', { exact: true })).toHaveAttribute('aria-invalid', 'false')
    await goToPreference(preview, 'place')
    await preview.getByLabel('Место', { exact: true }).fill('Парк')
    await finishPreferences(preview)
    await expect(preview.getByText(nextDay.split('-').reverse().join('.'), { exact: true })).toBeVisible()
    await expect(preview.getByText('19:47', { exact: true })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
