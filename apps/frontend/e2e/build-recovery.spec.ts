import { expect, test } from '@playwright/test'

test('chunk failure offers deliberate refresh and preserves constructor draft', async ({ page }) => {
  await page.goto('/constructor?category=meeting')
  await page.locator('#constructor-editor').getByRole('button', { name: 'Далее' }).click()
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.getByLabel('Послание', { exact: true }).fill('Не потерять при обновлении')
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('loventra:constructor-draft:v1'))).toContain('Не потерять при обновлении')
  await page.evaluate(() => {
    const event = new Event('vite:preloadError', { cancelable: true })
    Object.assign(event, { payload: new Error('Failed to fetch dynamically imported module') })
    window.dispatchEvent(event)
  })
  const notice = page.getByRole('region', { name: 'Обновление приложения' })
  await expect(notice.getByText('Не удалось загрузить часть приложения')).toBeVisible()
  await expect(page.getByLabel('Послание', { exact: true })).toHaveValue('Не потерять при обновлении')
  await notice.getByRole('button', { name: 'Обновить страницу' }).click()
  await expect(page.getByLabel('Послание', { exact: true })).toHaveValue('Не потерять при обновлении')
  await expect(notice).toHaveCount(0)
})

test('HTML is fresh and referenced assets use correct MIME types', async ({ request }) => {
  for (const path of ['/', '/constructor', '/account', '/admin/login', '/privacy', '/support']) {
    const response = await request.get(path)
    expect(response.ok(), path).toBeTruthy()
    expect(response.headers()['cache-control'], path).toContain('no-store')
    const html = await response.text()
    const assets = [...new Set(html.match(/\/_nuxt\/[\w.-]+\.(?:js|css)/g) ?? [])]
    expect(assets.length, path).toBeGreaterThan(0)
    for (const url of assets) {
      const asset = await request.head(url)
      expect(asset.status(), url).toBe(200)
      expect(asset.headers()['content-type'], url).toMatch(url.endsWith('.css') ? /text\/css/ : /javascript/)
    }
  }
  const missing = await request.get('/_nuxt/nonexistent-build-chunk.js')
  expect(missing.status()).toBe(404)
  const latest = await request.get('/_nuxt/builds/latest.json')
  expect(latest.ok()).toBeTruthy()
  expect(latest.headers()['cache-control']).toContain('no-store')
})

test('unknown page offers safe navigation instead of framework details', async ({ page }) => {
  const response = await page.goto('/nonexistent-loventra-page')
  expect(response?.status()).toBe(404)
  await expect(page.getByRole('heading', { name: 'Страница не найдена' })).toBeVisible()
  await page.getByRole('button', { name: 'На главную' }).click()
  await expect(page).toHaveURL(/\/$/)
})
