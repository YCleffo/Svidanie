import { expect, test } from '@playwright/test'
import { fillMeetingTime, goToPreference, finishPreferences } from './meeting-time'
import { defaultBackground } from '../shared/types/background'
import { futureIsoTimestamp } from './helpers/dates'

for (const width of [390, 1280]) {
  test('date, time and place are required for invitations without a meeting plan at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    const token = 'a'.repeat(43)
    const api = '**/api/public/invitations/' + token
    await page.route(api + '/access', route => route.fulfill({ json: { state: 'ready' } }))
    await page.route(api + '/open', route => route.fulfill({ status: 204 }))
    await page.route(api + '/reply', route => route.fulfill({ status: 204 }))
    await page.route(api, route => route.fulfill({ json: {
      title: 'Test', default_message: 'Hello', icon: 'heart', animation: 'fade',
      content: { recipient: '', message: '', theme: 'rose', background: defaultBackground(), mode: 'invitation' },
      attachments: [], responded: false, expires_at: futureIsoTimestamp(30),
    } }))
    await page.goto('/invite/' + token)
    const preview = page.getByRole('region', { name: 'Сценарий получателя' })
    await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
    await preview.getByRole('button', { name: 'Продолжить' }).click()
    await preview.getByRole('button', { name: 'Да, с удовольствием' }).click()
    const form = preview.locator('.recipient-form')
    const date = form.getByLabel('Дата', { exact: true })
    const time = form.getByLabel('Время', { exact: true })
    const place = form.getByLabel('Место', { exact: true })
    const finish = form.locator('button[type=submit]')
    await expect(form.locator(':required')).toHaveCount(2)
    await expect(date).toHaveJSProperty('required', true)
    await expect(time).toHaveJSProperty('required', true)
    await finish.click()
    await expect(form).toBeVisible()
    await expect(date).toBeFocused()
    await fillMeetingTime(preview)
    await time.fill('')
    await finish.click()
    await expect(form).toBeVisible()
    await expect(time).toBeFocused()
    await fillMeetingTime(preview)
    await date.fill('')
    await finish.click()
    await expect(form).toBeVisible()
    await fillMeetingTime(preview)
    await goToPreference(preview, 'place')
    await expect(place).toHaveJSProperty('required', true)
    await finish.click()
    await expect(form).toBeVisible()
    await expect(place).toBeFocused()
    await place.fill('   ')
    await finish.click()
    await expect(form).toBeVisible()
    await place.fill('Наше место')
    await finishPreferences(preview)
    await expect(preview.getByRole('heading', { name: 'До встречи!' })).toBeVisible()
    await expect(preview.locator('.recipient-summary dt')).toHaveCount(3)
  })
}
