import { openScenarioPreview } from './constructor-preview'
import { goToPreference } from './meeting-time'
import { expect, test } from '@playwright/test'
import type { Locator } from '@playwright/test'
import { defaultBackground } from '../shared/types/background'
import { futureIsoTimestamp } from './helpers/dates'

const accents = {
  rose: 'rgb(128, 54, 74)', sage: 'rgb(56, 87, 64)',
  cream: 'rgb(117, 80, 34)', midnight: 'rgb(73, 65, 106)',
  lavender: 'rgb(89, 64, 120)', peach: 'rgb(129, 63, 48)',
  navy: 'rgb(41, 77, 118)', olive: 'rgb(72, 91, 53)', berry: 'rgb(146, 38, 79)',
  'rose-vivid': 'rgb(74, 13, 38)', 'sage-vivid': 'rgb(11, 59, 36)',
  'cream-vivid': 'rgb(77, 51, 0)', 'midnight-vivid': 'rgb(67, 56, 202)',
  'lavender-vivid': 'rgb(46, 16, 101)', 'peach-vivid': 'rgb(84, 22, 0)',
  'navy-vivid': 'rgb(7, 28, 68)', 'olive-vivid': 'rgb(36, 50, 0)', 'berry-vivid': 'rgb(61, 0, 24)',
} as const

async function checkAccent(preview: Locator, color: string) {
  await expect(preview.locator('.recipient-stage .ui-button--primary').first()).toHaveCSS('background-color', color)
  await expect(preview.locator('.recipient-progress-track [data-complete=true]').first()).toHaveCSS('background-color', color)
}

test('constructor preview uses the selected theme instead of the audience palette', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/constructor?category=meeting&recipient=him')
  const panel = page.locator('#recipient-preview')
  const preview = panel.locator('.recipient-experience')
  const themes = page.locator('.theme-button')
  await expect(themes.first()).toBeVisible()
  const navigation = page.getByRole('group', { name: 'Навигация конструктора' })
  await navigation.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByRole('button', { name: 'Конверт', exact: true }).click()
  await navigation.getByRole('button', { name: 'Назад', exact: true }).click()
  await openScenarioPreview(page)
  const available = await themes.evaluateAll(elements => elements.map(el => el.getAttribute('data-theme')!))
  expect(available.length).toBeGreaterThan(1)
  for (const theme of available) {
    await themes.filter({ has: page.locator('.theme-swatch') }).and(page.locator('[data-theme="' + theme + '"]')).click()
    await expect(panel).toHaveAttribute('data-theme', theme)
    await checkAccent(preview, accents[theme as keyof typeof accents])
    await expect(page.locator('.constructor-navigation .ui-button--primary')).toHaveCSS('background-color', accents[theme as keyof typeof accents])
  }
  const color = accents[available.at(-1) as keyof typeof accents]
  await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
  await preview.getByRole('button', { name: 'Продолжить' }).click()
  await preview.getByRole('button', { name: 'Да, с удовольствием' }).click()
  await page.mouse.move(0, 0)
  await checkAccent(preview, color)
  await expect(preview.locator('.temporal-trigger').first()).toHaveCSS('color', color)
  await goToPreference(preview, 'place')
  await expect(preview.locator('.location-trigger')).toHaveCSS('color', color)
})

for (const [theme, color] of Object.entries(accents)) {
  test('public invitation theme ' + theme, async ({ page }) => {
    const token = 'a'.repeat(43)
    const path = '/api/public/invitations/' + token
    await page.route('**' + path + '/access', route => route.fulfill({ json: { state: 'ready', opens_at: null } }))
    await page.route('**' + path, route => route.fulfill({ json: {
      title: 'Test', default_message: 'Hello', icon: 'heart', animation: 'fade',
      content: { recipient: '', message: '', theme, background: defaultBackground(), mode: 'invitation' },
      attachments: [], responded: false, expires_at: futureIsoTimestamp(30),
    } }))
    await page.goto('/invite/' + token)
    await checkAccent(page.locator('.recipient-experience'), color)
  })
}
