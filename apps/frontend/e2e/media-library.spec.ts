import { createHmac } from 'node:crypto'
import { expect, test } from '@playwright/test'

test('creator uploads, views and removes private media in the account', async ({ page, baseURL }) => {
  const project = process.env.IDENTITY_TEST_PROJECT
  const token = process.env.TELEGRAM_BOT_TOKEN
  test.skip(!['svidanie-identity-test', 'svidanie-ci'].includes(project ?? '') || token !== 'synthetic-test-token', 'Requires isolated synthetic identity')
  if (!baseURL || !token) throw new Error('Missing isolated identity settings')
  const params = new URLSearchParams({ auth_date: String(Math.floor(Date.now() / 1000)), user: JSON.stringify({ id: 712345678, first_name: 'Media test' }) })
  params.sort()
  const data = Array.from(params.entries()).map(([key, value]) => key + '=' + value).join('\n')
  const secret = createHmac('sha256', 'WebAppData').update(token).digest()
  params.set('hash', createHmac('sha256', secret).update(data).digest('hex'))
  const login = await page.request.post('/api/identity/miniapp', { headers: { Origin: baseURL }, data: { init_data: params.toString() } })
  expect(login.status()).toBe(204)
  await page.goto('/account')
  await expect(page.getByRole('heading', { name: 'Мои медиа' })).toBeVisible()
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII=', 'base64')
  await page.getByLabel('Загрузить файл').setInputFiles({ name: 'sample.png', mimeType: 'image/png', buffer: png })
  const picture = page.getByRole('img', { name: 'Фото', exact: true })
  await expect(picture).toBeVisible()
  await expect.poll(() => picture.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBe(32)
  await page.getByRole('button', { name: 'Удалить', exact: true }).click()
  await expect(picture).toHaveCount(0)
  expect(await (await page.request.get('/api/media')).json()).toEqual([])
})
