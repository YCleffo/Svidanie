import { expect, test } from '@playwright/test'

test('occasion-specific landings preserve the constructor selection', async ({ page }) => {
  for (const [path, category, title] of [['date', 'meeting', 'на свидание'], ['birthday', 'birthday', 'с днём рождения'], ['march-8', 'spring', 'с 8 Марта']]) {
    await page.goto('/' + path)
    await expect(page.locator('.landing-title')).toContainText(title!)
    await expect(page.locator('.landing-category[aria-pressed=true]')).toBeVisible()
    await page.getByRole('link', { name: 'Попробовать конструктор' }).click()
    await expect(page).toHaveURL(/constructor.*category=/)
    expect(new URL(page.url()).searchParams.get('category')).toBe(category)
    await expect(page.getByRole('radio', { name: 'Для неё' })).toBeChecked()
  }
})

test('public reviews and partner invitation entry', async ({ page, request }) => {
  const publicReviews = await request.get('/api/reviews')
  expect(publicReviews.ok()).toBeTruthy()
  const rows = await publicReviews.json()
  for (const row of rows) {
    expect(Object.keys(row).sort()).toEqual(['alias', 'body', 'id', 'rating'])
  }
  await page.goto('/')
  if (rows.length) await expect(page.locator('.reviews-section')).toBeVisible()
  else await expect(page.locator('.reviews-section')).toHaveCount(0)
  await page.getByRole('link', { name: 'Партнёрская программа' }).click()
  await expect(page).toHaveURL(/\/partners$/)
  const code = 'a'.repeat(24)
  await page.goto('/partners?ref=' + code)
  await page.getByRole('link', { name: 'Принять приглашение партнёра' }).click()
  await expect(page).toHaveURL(/account.*ref=/)
  expect(new URL(page.url()).searchParams.get('ref')).toBe(code)
  expect((await request.get('/api/admin/community')).status()).toBe(401)
})
