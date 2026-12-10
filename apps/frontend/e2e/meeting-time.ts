import { expect, type Locator } from '@playwright/test'

export async function fillMeetingTime(preview: Locator) {
  const tomorrow = await preview.evaluate(() => {
    const d = new Date()
    d.setDate(d.getDate() + 1)
    return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-')
  })
  await preview.getByLabel('Дата', { exact: true }).fill(tomorrow)
  await preview.getByLabel('Время', { exact: true }).fill('18:30')
}
export async function goToPreference(preview: Locator, field: string) {
  const current = preview.locator('[data-preference]')
  for (let i = 0; i < 6; i++) {
    await expect(current).toBeVisible()
    const before = await current.getAttribute('data-preference')
    if (before === field) return
    await preview.locator('.recipient-form button[type=submit]').click()
    await expect(current).not.toHaveAttribute('data-preference', before!)
  }
  await expect(current).toHaveAttribute('data-preference', field)
}
export async function finishPreferences(preview: Locator) {
  const form = preview.locator('.recipient-form')
  for (let i = 0; i < 6; i++) {
    if (!await form.count()) break
    const preference = form.locator('[data-preference]')
    const before = await preference.count() ? await preference.getAttribute('data-preference') : null
    await form.locator('button[type=submit]').click()
    if (before) await expect(form.locator('[data-preference="' + before + '"]')).toHaveCount(0)
    else break
  }
  await expect(preview.locator('.recipient-stage')).toHaveAttribute('data-step', 'accepted')
}
