import type { Page } from '@playwright/test'

export async function openScenarioPreview(page: Page) {
  const mobile = page.getByRole('button', { name: 'Предпросмотр', exact: true })
  if (await mobile.isVisible()) await mobile.click()
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Сценарий', exact: true }).check()
}
