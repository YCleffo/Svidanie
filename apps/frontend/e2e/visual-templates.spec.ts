import { openRecipientOpening, openScenarioPreview } from './constructor-preview'
import { openMobilePreview, closeMobilePreview } from './helpers/mobile-preview'
import { expect, test, type Locator } from '@playwright/test'

async function expectCardEntrance(card: Locator) {
  await expect(card).toBeVisible()
  await expect(card).toHaveCSS('animation-name', /^invitation-card-enter(?:-|$)/)
  await expect(card).toHaveCSS('animation-duration', '0.35s')
  await expect(card).toHaveCSS('box-shadow', 'none')
}

test('all occasion landings share the same card entrance and have no card or frame shadow', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  for (const path of ['/date', '/birthday', '/march-8', '/february-23', '/valentine', '/new-year']) {
    await page.goto(path)
    const frame = page.locator('.landing-card-wrap')
    await expectCardEntrance(frame.locator('.invitation-card'))
    await expect(frame).toHaveCSS('box-shadow', 'none')
  }
  await page.getByRole('button', { name: 'Отключить эффекты', exact: true }).click()
  const card = page.locator('.landing-card-wrap .invitation-card')
  await expect(card).toHaveCSS('animation-name', 'none')
  await expect(card).toHaveCSS('opacity', '1')
})

for (const width of [320, 1280]) {
  test('the scenario and card tabs share the same entrance at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await page.goto('/constructor?category=new-year')
    await openMobilePreview(page)
    await openScenarioPreview(page)
    const preview = page.locator('#recipient-preview')
    await openRecipientOpening(preview)
    const scenarioCard = preview.locator('.recipient-stage .invitation-card')
    await expectCardEntrance(scenarioCard)
    await expect(scenarioCard.locator('.card-ornaments > span').first()).toHaveCSS('animation-name', 'card-celebrate')
    await preview.getByRole('radio', { name: 'Открытка', exact: true }).check()
    const card = preview.locator('.constructor-final-preview .invitation-card')
    await expectCardEntrance(card)
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await expect(card).toHaveCSS('animation-name', 'none')
    await expect(card).toHaveCSS('opacity', '1')
  })
}

for (const width of [320, 390, 1280]) {
  test('original date template and reduced motion at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/constructor')
    await page.getByRole('button', { name: 'Свидание', exact: true }).click()
    await page.getByRole('button', { name: /Вечер вдвоём/ }).click()
    await openMobilePreview(page)
    await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
    const card = page.locator('.invitation-card')
    await expect(card).toHaveAttribute('data-theme', 'midnight-vivid')
    await expect(card).toHaveAttribute('data-animation', 'unfold')
    await expect(card).toHaveCSS('animation-name', 'none')
    expect(await card.locator('.envelope-paper').evaluate(node => getComputedStyle(node).animationName)).toBe('none')
    await closeMobilePreview(page)
    await page.getByRole('button', { name: 'Розовый', exact: true }).click()
    await openMobilePreview(page)
    await expect(card).toHaveAttribute('data-theme', 'rose')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
test('holiday themes keep greeting flow', async ({ page }) => {
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await page.getByRole('button', { name: /Праздничный сюрприз/ }).click()
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
  await expect(page.locator('.invitation-card')).toHaveAttribute('data-animation', 'celebrate')
  await page.getByRole('button', { name: '8 Марта', exact: true }).click()
  await page.getByRole('button', { name: /Весенние цветы/ }).click()
  await expect(page.locator('.invitation-card')).toHaveAttribute('data-animation', 'bloom')
  await page.getByRole('button', { name: 'Далее' }).click()
  await page.getByRole('button', { name: 'Далее' }).click()
  await openScenarioPreview(page)
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  await openRecipientOpening(preview)
  await preview.getByRole('button', { name: 'Продолжить' }).click()
  await expect(preview.getByRole('heading', { name: 'Весенний сюрприз' })).toBeVisible()
  await preview.getByRole('button', { name: 'Открыть сюрприз' }).click()
  await expect(preview.getByRole('button', { name: 'Букет' })).toBeVisible()
  await preview.getByRole('button', { name: 'Завершить' }).click()
  await expect(preview.getByRole('heading', { name: 'Пусть день будет прекрасным!' })).toBeVisible()
})
