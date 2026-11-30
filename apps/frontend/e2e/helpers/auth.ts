import { createHmac } from 'node:crypto'
import type { APIRequestContext } from '@playwright/test'
import { expect } from '@playwright/test'

export function buildInitData(botToken: string, user: Record<string, unknown> = { id: Date.now(), first_name: 'Test' }): string {
  const params = new URLSearchParams({
    auth_date: String(Math.floor(Date.now() / 1000)),
    user: JSON.stringify(user),
  })
  params.sort()
  const msg = [...params.entries()].map(([key, value]) => `${key}=${value}`).join('\n')
  const secret = createHmac('sha256', 'WebAppData').update(botToken).digest()
  params.set('hash', createHmac('sha256', secret).update(msg).digest('hex'))
  return params.toString()
}

export async function loginMiniApp(
  request: APIRequestContext,
  headers: Record<string, string>,
  botToken: string,
  user: Record<string, unknown> = { id: Date.now(), first_name: 'Test' },
): Promise<void> {
  const response = await request.post('/api/identity/miniapp', {
    headers,
    data: { init_data: buildInitData(botToken, user) },
  })
  expect(response.status()).toBe(204)
}

export async function loginAdmin(
  request: APIRequestContext,
  headers: Record<string, string>,
  login: string,
  password: string,
): Promise<void> {
  const response = await request.post('/api/auth/login', {
    headers,
    data: { login, password },
  })
  expect(response.status()).toBe(200)
}
