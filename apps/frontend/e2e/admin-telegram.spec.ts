import { expect, test } from '@playwright/test'
import type { AdminTelegramLink } from '../shared/types/admin'

test('administrator links, rebinds and unlinks Telegram without dropping the old binding prematurely', async ({ page }) => {
  const initial: AdminTelegramLink = { available: true, telegram_id: 100, username: 'old_bot_user', request_id: null, status: 'idle', candidate_id: null, candidate_username: null, expires_at: null }
  let state = { ...initial }
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/auth/telegram', route => route.fulfill({ json: state }))
  await page.route('**/api/auth/telegram/challenge', route => {
    expect(route.request().postDataJSON()).toEqual({ password: 'synthetic-password' })
    state = { ...state, request_id: 'request-1', status: 'pending' }
    return route.fulfill({ json: { url: 'https://t.me/synthetic_bot?start=adm_test', request_id: 'request-1', expires_in: 300 } })
  })
  await page.route('**/api/auth/telegram/confirm', route => {
    expect(route.request().postDataJSON()).toEqual({ request_id: 'request-1' })
    state = { ...initial, telegram_id: 200, username: 'new_bot_user' }
    return route.fulfill({ json: state })
  })
  await page.route('**/api/auth/telegram/unlink', route => {
    expect(route.request().postDataJSON()).toEqual({ password: 'synthetic-password' })
    state = { ...initial, telegram_id: null, username: null }
    return route.fulfill({ json: state })
  })
  await page.goto('/admin/profile')
  await expect(page.getByText(/@old_bot_user/)).toBeVisible()
  await page.getByRole('button', { name: 'Перепривязать Telegram', exact: true }).click()
  await page.getByRole('dialog').getByLabel('Текущий пароль', { exact: true }).fill('synthetic-password')
  await page.getByRole('button', { name: 'Продолжить', exact: true }).click()
  await expect(page.getByRole('link', { name: 'Открыть Telegram' })).toBeVisible()
  await expect(page.getByText(/@old_bot_user/)).toBeVisible()
  state = { ...state, status: 'confirmed', candidate_id: 200, candidate_username: 'new_bot_user' }
  await page.getByRole('button', { name: 'Обновить статус', exact: true }).click()
  await expect(page.getByText(/@new_bot_user/)).toBeVisible()
  await page.getByRole('button', { name: 'Завершить привязку' }).click()
  await expect(page.getByText(/@old_bot_user/)).toHaveCount(0)
  await expect(page.getByText(/@new_bot_user/)).toBeVisible()
  await page.getByRole('button', { name: 'Отвязать Telegram', exact: true }).click()
  await page.getByRole('dialog').getByLabel('Текущий пароль', { exact: true }).fill('synthetic-password')
  await page.getByRole('button', { name: 'Отвязать', exact: true }).click()
  await expect(page.getByText('Telegram не привязан.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Привязать Telegram', exact: true })).toBeVisible()
})
