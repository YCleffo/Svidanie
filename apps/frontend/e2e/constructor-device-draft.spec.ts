import { expect, test } from '@playwright/test'

test('automatic device draft restores in a new tab only for the same creator', async ({ context, page }) => {
  let creator = 'r1-creator-a'
  await context.route('**/api/identity/me', route => route.fulfill({ json: { id: creator, display_name: creator, username: null } }))
  await context.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.goto('/constructor')
  await expect(page.getByRole('switch', { name: 'Сохранять на устройстве' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Личное имя')
  await expect.poll(() => page.evaluate(() => Object.values(localStorage).some(value => value.includes('Личное имя')))).toBe(true)
  await page.close()
  const other = await context.newPage()
  await other.goto('/constructor')
  await expect(other.getByLabel('Имя получателя')).toHaveValue('Личное имя')
  await other.close()
  creator = 'r1-creator-b'
  const stranger = await context.newPage()
  await stranger.goto('/constructor')
  await stranger.getByRole('button', { name: 'Далее', exact: true }).click()
  await expect(stranger.getByLabel('Имя получателя')).toHaveValue('')
  await expect(stranger.getByRole('switch', { name: 'Сохранять на устройстве' })).toHaveCount(0)
})

test('the preview arrow is remembered for the restored card, not for new cards or other creators', async ({ context, page }) => {
  let creator = 'preview-guide-creator-a'
  await context.route('**/api/identity/me', route => route.fulfill({ json: { id: creator, display_name: creator, username: null } }))
  await context.route('**/api/media', route => route.fulfill({ json: [] }))
  const width = { width: 390, height: 844 }
  await page.setViewportSize(width)
  await page.goto('/constructor?category=meeting')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Сохранённая открытка')
  await expect(page.getByRole('button', { name: 'Посмотреть открытку', exact: true })).toBeVisible()
  await expect.poll(() => page.evaluate(id => localStorage.getItem('loventra:constructor-device:v1:creator:' + id), creator)).toContain('"previewGuideSeenRevision":2')
  await page.close()

  const restored = await context.newPage()
  try {
    await restored.setViewportSize(width)
    await restored.goto('/constructor?category=meeting')
    const recipient = restored.getByLabel('Имя получателя')
    const arrow = restored.getByRole('button', { name: 'Посмотреть открытку', exact: true })
    await expect(recipient).toHaveValue('Сохранённая открытка')
    await recipient.fill('Изменение той же открытки')
    await expect(arrow).toHaveCount(0)
    await restored.goto('/constructor?category=valentine')
    await restored.getByRole('button', { name: 'Далее', exact: true }).click()
    await recipient.fill('Другая открытка')
    await expect(arrow).toBeVisible()
  } finally { await restored.close() }

  creator = 'preview-guide-creator-b'
  const other = await context.newPage()
  try {
    await other.setViewportSize(width)
    await other.goto('/constructor?category=meeting')
    await other.getByRole('button', { name: 'Далее', exact: true }).click()
    const recipient = other.getByLabel('Имя получателя')
    await expect(recipient).toHaveValue('')
    await recipient.fill('Открытка другого автора')
    await expect(other.getByRole('button', { name: 'Посмотреть открытку', exact: true })).toBeVisible()
  } finally { await other.close() }
})
