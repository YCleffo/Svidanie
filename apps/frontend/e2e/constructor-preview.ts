import { expect, type Locator, type Page } from '@playwright/test'
import { finishPreferences } from './meeting-time'

export async function openScenarioPreview(page: Page) {
  const mobile = page.getByRole('button', { name: 'Предпросмотр', exact: true })
  const dialog = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
  if (await mobile.isVisible() && !(await dialog.isVisible())) await mobile.click()
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Сценарий', exact: true }).check()
}

export async function openRecipientOpening(scope: Page | Locator) {
  const action = scope.getByRole('button', { name: 'Открыть', exact: true })
  await expect(action).toBeEnabled()
  if (await action.evaluate(el => el.classList.contains('scratch-surface'))) await action.press('Enter')
  else await action.click()
}

export async function finishConstructorReview(page: Page, { stayInPreview = false } = {}) {
  const mobile = page.getByRole('button', { name: 'Предпросмотр', exact: true })
  const dialog = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
  if (await mobile.isVisible() && !(await dialog.isVisible())) await mobile.click()
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Сценарий', exact: true }).check()
  const preview = page.locator('#recipient-preview')
  const stage = preview.locator('.recipient-stage:not(.opening-effect-demo)')
  for (let count = 0; count < 12; count++) {
    const current = await stage.getAttribute('data-step')
    if (['accepted', 'finished'].includes(current ?? '')) break
    if (current === 'opening') {
      await openRecipientOpening(stage)
    } else if (current === 'preferences') {
      await finishPreferences(preview)
    } else {
      await stage.locator('.ui-button--primary').first().click()
    }
    await expect(stage).not.toHaveAttribute('data-step', current!)
  }
  await expect(stage).toHaveAttribute('data-step', /^(accepted|finished)$/)
  const publication = page.getByRole('button', { name: 'К оформлению', exact: true })
  if (!stayInPreview && await publication.isVisible()) await publication.click()
}
