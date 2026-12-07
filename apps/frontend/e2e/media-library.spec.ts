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
  const picker = page.locator('.media-library')
  const input = picker.getByLabel('Медиафайл')
  // setInputFiles bypasses native disabled-state checks; wait until the initial
  // library fetch completes before simulating a real user selecting a file.
  await expect(picker.getByRole('button', { name: 'Выбрать файл' })).toBeEnabled()
  await expect(input).toBeEnabled()
  const uploaded = page.waitForResponse(response => new URL(response.url()).pathname === '/api/media/image' && response.request().method() === 'POST')
  await input.setInputFiles({ name: 'sample.png', mimeType: 'image/png', buffer: png })
  expect((await uploaded).status()).toBe(201)
  await expect(picker.getByText('Файл загружен.', { exact: true })).toBeVisible()
  const picture = page.getByRole('img', { name: 'Фото', exact: true })
  await expect(picture).toBeVisible()
  await expect.poll(() => picture.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBe(32)
  await picker.getByRole('button', { name: 'Удалить', exact: true }).click()
  const deleted = page.waitForResponse(response => new URL(response.url()).pathname.startsWith('/api/media/') && response.request().method() === 'DELETE')
  await page.getByRole('dialog').getByRole('button', { name: 'Удалить', exact: true }).click()
  expect((await deleted).status()).toBe(204)
  await expect(picture).toHaveCount(0)
  expect(await (await page.request.get('/api/media')).json()).toEqual([])
})

test('account shares the constructor picker and reports upload processing and retry', async ({ page }) => {
  await page.route('**/api/identity/me', route => route.fulfill({ json: { id: 'media-fixture', display_name: 'Fixture', username: null } }))
  await page.route('**/api/invitations', route => route.fulfill({ json: [] }))
  await page.route('**/api/payments/orders', route => route.fulfill({ json: [] }))
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII=', 'base64')
  const asset = { id: 'media-fixture', kind: 'image', size: png.length, expires_at: '2099-01-01T00:00:00Z' }
  let uploaded = false
  let attempts = 0
  const keys: string[] = []
  let release: (() => void) | undefined
  await page.route('**/api/media', route => route.fulfill({ json: uploaded ? [asset] : [] }))
  await page.route('**/api/media/media-fixture/content', route => route.fulfill({ body: png, contentType: 'image/png' }))
  await page.route('**/api/media/image', async route => {
    keys.push(route.request().headers()['idempotency-key'] ?? '')
    attempts++
    if (attempts === 1) {
      await new Promise<void>(resolve => { release = resolve })
      return route.fulfill({ status: 429, json: { detail: 'Busy' } })
    }
    uploaded = true
    return route.fulfill({ status: 201, json: asset })
  })
  // A routed request does not complete the browser's upload phase until the
  // response is fulfilled. Drive the native upload events deterministically.
  await page.addInitScript(() => {
    const open = XMLHttpRequest.prototype.open
    const send = XMLHttpRequest.prototype.send
    const mediaRequests = new WeakSet<XMLHttpRequest>()
    XMLHttpRequest.prototype.open = function (method: string, url: string | URL, ...args: unknown[]) {
      if (method === 'POST' && String(url).endsWith('/api/media/image')) mediaRequests.add(this)
      Reflect.apply(open, this, [method, url, ...args])
    }
    XMLHttpRequest.prototype.send = function (body?: Document | XMLHttpRequestBodyInit | null) {
      if (mediaRequests.has(this)) {
        const upload = this.upload
        document.addEventListener('fixture-media-progress', () => {
          upload.dispatchEvent(new ProgressEvent('progress', { lengthComputable: true, loaded: 1, total: 4 }))
        }, { once: true })
        document.addEventListener('fixture-media-uploaded', () => {
          upload.dispatchEvent(new ProgressEvent('load', { lengthComputable: true, loaded: 4, total: 4 }))
        }, { once: true })
      }
      Reflect.apply(send, this, [body])
    }
  })
  await page.goto('/account')
  const library = page.locator('.media-library')
  await expect(library.getByRole('heading', { name: 'Мои медиа' })).toBeVisible()
  await expect(page.locator('.ambient-toggle')).toHaveCount(0)
  const zone = library.locator('.media-drop')
  await expect(zone).toBeEnabled()
  const transfer = await page.evaluateHandle(() => {
    const data = new DataTransfer()
    data.items.add(new File(['fixture'], 'sample.png', { type: 'image/png' }))
    return data
  })
  await zone.dispatchEvent('dragover', { dataTransfer: transfer })
  await expect(zone).toHaveAttribute('data-dragging', 'true')
  await zone.dispatchEvent('drop', { dataTransfer: transfer })
  await expect(library.getByRole('progressbar')).toBeVisible()
  await expect.poll(() => attempts).toBe(1)
  await page.evaluate(() => document.dispatchEvent(new Event('fixture-media-progress')))
  await expect(library.getByRole('progressbar')).toHaveAttribute('value', '25')
  await page.evaluate(() => document.dispatchEvent(new Event('fixture-media-uploaded')))
  await expect(library.getByText('Обработка…', { exact: true })).toBeVisible()
  await expect(zone).toBeDisabled()
  await expect.poll(() => attempts).toBe(1)
  release?.()
  await expect(library.getByRole('alert')).toContainText('Сервер занят')
  await library.getByRole('button', { name: 'Повторить загрузку' }).click()
  await expect(library.getByText('Файл загружен.', { exact: true })).toBeVisible()
  await expect(library.getByRole('img', { name: 'Фото', exact: true })).toBeVisible()
  expect(keys[0]).toMatch(/^[a-f0-9-]{36}$/)
  expect(keys[1]).toBe(keys[0])
  await transfer.dispose()
})
