import type { Locator } from '@playwright/test'

export async function fillMeetingTime(preview: Locator) {
  const tomorrow = await preview.evaluate(() => {
    const d = new Date()
    d.setDate(d.getDate() + 1)
    return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-')
  })
  await preview.getByLabel('Дата', { exact: true }).fill(tomorrow)
  await preview.getByLabel('Время', { exact: true }).fill('18:30')
}