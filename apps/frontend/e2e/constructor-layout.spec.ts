import { openRecipientOpening, openScenarioPreview } from './constructor-preview'
import { expect, test } from '@playwright/test'
import { openMobilePreview } from './helpers/mobile-preview'
import { finishPreferences } from './meeting-time'

const entrances = [
  ['/date', 'meeting'],
  ['/birthday', 'birthday'],
  ['/march-8', 'spring'],
  ['/february-23', 'february-23'],
  ['/new-year', 'new-year'],
  ['/valentine', 'valentine'],
] as const

test('all occasions share one layout and the same three viewing phases', async ({ page }) => {
  test.setTimeout(60_000)
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const [landing, category] of entrances) {
    await page.goto(landing)
    const action = page.locator('.landing-action')
    const target = new URL((await action.getAttribute('href'))!, page.url())
    expect(target.pathname).toBe('/constructor')
    expect(target.searchParams.get('category')).toBe(category)
    await action.click()
    const editor = page.locator('#constructor-editor')
    const preview = page.locator('#recipient-preview')
    await expect(page.getByRole('main', { name: 'Конструктор открыток' })).toHaveCount(1)
    await expect(preview).toBeVisible()
    await expect(preview.getByRole('region', { name: 'Готовая открытка' })).toBeVisible()
    await expect(preview.locator('.phone-mockup')).toBeVisible()
    await openScenarioPreview(page)
    const stage = preview.locator('.recipient-stage')
    const track = preview.locator('.recipient-progress-track')
    const assertPhase = async (phase: number) => {
      await expect(preview.locator('.recipient-progress-label')).toContainText('Этап ' + phase + ' из 3')
      await expect(track.locator('span')).toHaveCount(3)
      await expect(track.locator('[data-complete=true]')).toHaveCount(phase)
    }
    await expect(stage).toBeVisible()
    await expect(stage).toHaveAttribute('data-step', 'opening')
    await assertPhase(1)
    await expect(preview).toHaveCSS('background-color', 'rgb(255, 255, 255)')
    await expect(stage).toHaveCSS('padding', '18px 0px')
    await expect(stage).toHaveCSS('margin-top', '0px')
    await expect(preview.locator('.recipient-experience')).toHaveCSS('border-top-width', '0px')
    await expect(editor.locator('.constructor-navigation')).toHaveCSS('border-top-width', '0px')
    const radius = await editor.evaluate(el => getComputedStyle(el).getPropertyValue('--radius').trim())
    for (const surface of [editor, preview, stage]) {
      await expect(surface).toHaveCSS('border-radius', radius)
    }
    for (const surface of [preview.locator('.recipient-experience'), stage]) {
      await expect(surface).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
      await expect(surface).toHaveCSS('border-top-width', '0px')
    }
    const choices = editor.locator('.option-button, .template-style, .theme-button, .ambient-option')
    expect(await choices.evaluateAll(elements => elements.every(el => {
      const style = getComputedStyle(el)
      return style.borderRadius === style.getPropertyValue('--ui-control-radius').trim()
    }))).toBe(true)
    await openRecipientOpening(stage)
    await assertPhase(2)
    await stage.getByRole('button', { name: 'Продолжить', exact: true }).click()
    await expect(stage).not.toHaveAttribute('data-step', 'message')
    const next = await stage.getAttribute('data-step')
    if (next === 'decision') {
      await assertPhase(2)
      await stage.getByRole('button', { name: 'Да, с удовольствием', exact: true }).click()
      await expect(stage).toHaveAttribute('data-step', 'preferences')
      await assertPhase(2)
      await finishPreferences(preview)
    } else if (next === 'gift') {
      await assertPhase(2)
      await stage.getByRole('button', { name: 'Открыть сюрприз', exact: true }).click()
      await expect(stage).toHaveAttribute('data-step', 'wish')
      await assertPhase(2)
      await stage.locator('button[type=submit]').click()
      await expect(stage).toHaveAttribute('data-step', 'finished')
    } else {
      expect(next).toBe('finished')
    }
    await assertPhase(3)
    await expect(stage).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
    await expect(stage).toHaveCSS('border-radius', radius)
  }
})

test('mobile preview and navigation use the same borderless layout for contrasting occasions', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 })
  for (const category of ['meeting', 'birthday', 'valentine']) {
    await page.goto('/constructor?category=' + category)
    await expect(page.locator('.constructor-navigation')).toHaveCSS('border-top-width', '0px')
    await openMobilePreview(page)
    const dialog = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
    await expect(dialog.getByRole('region', { name: 'Готовая открытка' })).toBeVisible()
    await dialog.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Сценарий', exact: true }).check()
    const stage = dialog.locator('.recipient-stage[data-step=opening]')
    await expect(dialog.locator('.recipient-progress-label')).toContainText('Этап 1 из 3')
    await expect(dialog.locator('.recipient-progress-track span')).toHaveCount(3)
    const radius = await dialog.evaluate(el => getComputedStyle(el).getPropertyValue('--radius').trim())
    await expect(dialog).toHaveCSS('border-top-left-radius', radius)
    await expect(stage).toHaveCSS('border-radius', radius)
    await expect(stage).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
    await expect(dialog.locator('.recipient-experience')).toHaveCSS('border-top-width', '0px')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  }
})
