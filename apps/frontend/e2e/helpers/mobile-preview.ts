import { expect, type Page } from '@playwright/test'

export async function openMobilePreview(page: Page) {
  if ((page.viewportSize()?.width ?? 1280) >= 760) return
  const dialog = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
  if (!(await dialog.isVisible())) await page.getByRole('button', { name: 'Предпросмотр', exact: true }).click()
  await expect(dialog).toBeVisible()
}
export async function closeMobilePreview(page: Page) {
  if ((page.viewportSize()?.width ?? 1280) >= 760) return
  const dialog = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
  if (await dialog.isVisible()) await dialog.getByRole('button', { name: 'Вернуться к редактированию' }).click()
  await expect(dialog).toBeHidden()
}
