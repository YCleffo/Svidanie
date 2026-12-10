import { finishConstructorReview } from './constructor-preview'
import { expect, test } from '@playwright/test'

const token = 'A'.repeat(43)
const api = '**/api/public/invitations/' + token

test('network failure is retryable but an expired link is not', async ({ page }) => {
  let calls = 0
  await page.route(api + '/access', async route => {
    calls++
    if (calls === 1) await route.abort('failed')
    else await route.fulfill({ status: 410, json: { detail: 'Expired' } })
  })
  await page.goto('/invite/' + token)
  await expect(page.getByText(/Не удалось загрузить открытку/)).toBeVisible()
  await page.getByRole('button', { name: 'Повторить попытку' }).click()
  await expect(page.getByText('Срок действия приглашения истёк.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Повторить попытку' })).toHaveCount(0)
  expect(calls).toBe(2)
})

test('PIN network failure preserves the input; incorrect PIN clears it', async ({ page }) => {
  let calls = 0
  await page.route(api + '/access', route => route.fulfill({ json: { state: 'pin_required', pin_digits: 6, pin_question: 'Введите код' } }))
  await page.route(api + '/unlock', async route => {
    calls++
    if (calls === 1) await route.abort('failed')
    else await route.fulfill({ status: 403, json: { detail: 'Incorrect PIN' } })
  })
  await page.goto('/invite/' + token)
  const pin = page.getByLabel('PIN-код', { exact: true })
  await pin.fill('123456')
  await page.getByRole('button', { name: 'Открыть открытку' }).click()
  await expect(page.getByText(/Не удалось проверить PIN-код/)).toBeVisible()
  await expect(pin).toHaveValue('123456')
  await page.getByRole('button', { name: 'Открыть открытку' }).click()
  await expect(page.getByText('Не удалось открыть. Проверьте PIN-код.')).toBeVisible()
  await expect(pin).toHaveValue('')
  expect(calls).toBe(2)
})

test('scheduled invitation stops automatic polling after an unsuccessful check', async ({ page }) => {
  let calls = 0
  await page.route(api + '/access', async route => {
    calls++
    if (calls === 1) await route.fulfill({ json: { state: 'scheduled', opens_at: new Date(Date.now() - 1000).toISOString() } })
    else await route.fulfill({ status: 503, json: { detail: 'Unavailable' } })
  })
  await page.goto('/invite/' + token)
  await expect(page.getByRole('button', { name: 'Повторить попытку' })).toBeVisible()
  await page.waitForTimeout(2200)
  expect(calls).toBe(2)
  await page.getByRole('button', { name: 'Повторить попытку' }).click()
  await expect.poll(() => calls).toBe(3)
})

test('lost creation response recovers the committed result without another POST', async ({ page }) => {
  let key = ''
  let posts = 0
  let lookups = 0
  await page.route('**/api/identity/me', route => route.fulfill({ json: { id: 'test-creator', display_name: 'Тест', username: null } }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.route('**/api/invitations', async route => {
    posts++
    key = route.request().headers()['idempotency-key'] ?? ''
    await route.abort('failed')
  })
  await page.route('**/api/invitations/creation/*', async route => {
    lookups++
    expect(route.request().url()).toContain(key)
    await route.fulfill({ json: { id: 'committed-invitation' } })
  })
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await finishConstructorReview(page)
  await page.getByRole('button', { name: 'Сохранить открытку' }).click()
  await expect(page.getByText(/Сервер не подтвердил сохранение/)).toBeVisible()
  expect(key).toMatch(/^[a-f0-9-]{36}$/)
  await page.reload()
  await expect(page.getByText('Открытка сохранена.', { exact: true })).toBeVisible()
  expect(posts).toBe(1)
  expect(lookups).toBe(1)
  expect(await page.evaluate(() => sessionStorage.getItem('loventra:constructor-draft:v1'))).toBeNull()
})

test('expired identity does not expose or erase an authenticated draft', async ({ page }) => {
  let loggedIn = true
  await page.route('**/api/identity/me', route => loggedIn
    ? route.fulfill({ json: { id: 'test-creator', display_name: 'Тест', username: null } })
    : route.fulfill({ status: 401, json: {} }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Личное имя')
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('loventra:constructor-draft:v1'))).toContain('Личное имя')
  loggedIn = false
  await page.reload()
  await expect(page.getByText(/Войдите в прежний аккаунт/)).toBeVisible()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await expect(page.getByLabel('Имя получателя')).toHaveValue('')
  loggedIn = true
  await page.reload()
  await expect(page.getByLabel('Имя получателя')).toHaveValue('Личное имя')
})

test('partial upload failure retries only the unfinished file with the same operation key', async ({ page }) => {
  const calls: string[] = []
  const savedAsset = { id: '00000000-0000-4000-8000-000000000001', kind: 'image', size: 100, mime: 'image/png' }
  const secondAsset = { ...savedAsset, id: '00000000-0000-4000-8000-000000000002' }
  await page.route('**/api/identity/me', route => route.fulfill({ json: { id: 'test-creator', display_name: 'Тест', username: null } }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.route('**/api/media/image', async route => {
    calls.push(route.request().headers()['idempotency-key'] ?? '')
    if (calls.length === 2) await route.abort('failed')
    else await route.fulfill({ status: 201, json: calls.length === 1 ? savedAsset : secondAsset })
  })
  await page.route('**/api/invitations', async route => {
    expect(route.request().postDataJSON().media_ids).toEqual([savedAsset.id, secondAsset.id])
    await route.fulfill({ status: 201, json: { id: 'committed-invitation' } })
  })
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  const file = page.getByLabel('Медиафайл')
  const buffer = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aY1sAAAAASUVORK5CYII=', 'base64')
  await file.setInputFiles({ name: 'one.png', mimeType: 'image/png', buffer })
  await file.setInputFiles({ name: 'two.png', mimeType: 'image/png', buffer })
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await finishConstructorReview(page)
  await page.getByRole('button', { name: 'Сохранить открытку' }).click()
  await expect(page.getByText(/Не удалось загрузить вложение/)).toBeVisible()
  expect(calls).toHaveLength(2)
  await page.getByRole('button', { name: 'Сохранить открытку' }).click()
  await expect(page.getByText('Открытка сохранена.', { exact: true })).toBeVisible()
  expect(calls).toHaveLength(3)
  expect(calls[0]).not.toBe(calls[1])
  expect(calls[1]).toBe(calls[2])
})
