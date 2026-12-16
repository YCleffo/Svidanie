import { expect, test } from '@playwright/test'

const origin = process.env.E2E_SITE_ORIGIN || ''
const enabled = process.env.E2E_INDEX_PUBLIC === 'true' && !!origin
const publicRoutes = ['/', '/date', '/birthday', '/march-8', '/february-23', '/valentine', '/new-year', '/partners']
test('SSR public metadata, canonical URLs and sitemap use only configured origin', async ({ page, request }) => {
  const descriptions = new Set<string>()
  for (const path of publicRoutes) {
    const response = await page.goto(path)
    expect(response?.status()).toBe(200)
    await expect(page.locator('meta[name=robots]')).toHaveAttribute('content', enabled ? 'index, follow' : /noindex/)
    expect(response?.headers()['x-robots-tag'] ?? '').toBe(enabled ? '' : 'noindex, nofollow, noarchive')
    const html = await (await request.get(path + '?ref=synthetic-ref', { headers: { 'X-Forwarded-Host': 'spoof.invalid' } })).text()
    expect(html).toContain('property="og:title"')
    expect(html).not.toContain('spoof.invalid')
    expect(html).not.toMatch(/property="og:url"[^>]+synthetic-ref/)
    await expect(page.locator('script[type="application/ld+json"]')).toHaveCount(enabled ? 1 : 0)
    if (enabled) {
      const schema = JSON.parse((await page.locator('script[type="application/ld+json"]').textContent())!)
      expect(schema['@graph'][1].url).toBe(origin + path)
    }
    descriptions.add((await page.locator('meta[name=description]').getAttribute('content'))!)
    if (origin) {
      await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href', origin + path)
      await expect(page.locator('meta[property="og:url"]')).toHaveAttribute('content', origin + path)
      const image = (await page.locator('meta[property="og:image"]').getAttribute('content'))!
      expect(image).toMatch(new RegExp('^' + origin.replaceAll('.', '\\.') + '/og/'))
      const asset = await request.get(new URL(image).pathname)
      expect(asset.ok()).toBeTruthy()
      expect(asset.headers()['content-type']).toContain('image/png')
      const bytes = await asset.body()
      expect(bytes.readUInt32BE(16)).toBe(1200)
      expect(bytes.readUInt32BE(20)).toBe(630)
    } else {
      await expect(page.locator('link[rel=canonical]')).toHaveCount(0)
      await expect(page.locator('meta[property="og:image"]')).toHaveCount(0)
    }
  }
  expect(descriptions.size).toBe(publicRoutes.length)
  const robotsResponse = await request.get('/robots.txt')
  const sitemap = await request.get('/sitemap.xml')
  expect(robotsResponse.ok()).toBeTruthy()
  expect(robotsResponse.headers()['content-type']).toContain('text/plain')
  expect(sitemap.ok()).toBeTruthy()
  expect(sitemap.headers()['content-type']).toContain('application/xml')
  const robots = await robotsResponse.text()
  const xml = await sitemap.text()
  expect(xml.match(/<loc>/g)?.length ?? 0).toBe(enabled ? publicRoutes.length : 0)
  if (enabled) {
    expect(robotsResponse.headers()['x-robots-tag']).toBeUndefined()
    expect(sitemap.headers()['x-robots-tag']).toBeUndefined()
    expect(robots).not.toContain('Disallow: /\n')
    expect(robots).toContain('Sitemap: ' + origin + '/sitemap.xml')
    for (const path of publicRoutes) expect(xml).toContain('<loc>' + origin + path + '</loc>')
  } else expect(robots).toContain('Disallow: /\n')
  expect(xml).not.toMatch(/\/invite\/|\/account|\/admin|\/constructor|\/offer/)
})

test('private pages and API never expose social metadata or allow indexing', async ({ request }) => {
  const token = 'a'.repeat(43)
  for (const path of ['/invite/' + token, '/account', '/admin/login', '/constructor', '/offer', '/missing-seo-page']) {
    const response = await request.get(path)
    expect(response.headers()['x-robots-tag']).toContain('noindex')
    const html = await response.text()
    expect(html).not.toMatch(/property="og:(title|image|url|description)"/)
    expect(html).not.toContain('rel="canonical"')
    expect(html).not.toContain('application/ld+json')
  }
  expect((await request.get('/api/public/invitations/' + token + '/access')).headers()['x-robots-tag']).toContain('noindex')
})

test('legacy routes redirect to canonical destinations, without forwarding arbitrary query parameters', async ({ request, page }) => {
  for (const [from, to] of Object.entries({
    '/meeting': '/date', '/dr': '/birthday', '/8marta': '/march-8', '/meeting/oferta': '/offer', '/meeting/privacy': '/privacy',
    '/meeting/originalnoe': '/constructor?category=meeting&template=meeting-evening',
  })) {
    const response = await request.get(from + '?secret=never-forward', { maxRedirects: 0 })
    expect(response.status()).toBe(308)
    expect(response.headers().location).toBe(to)
  }
  await page.goto('/meeting/originalnoe')
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
  await expect(page.locator('.invitation-card')).toHaveAttribute('data-theme', 'midnight-vivid')
  await page.goto('/meeting#checkout')
  await expect(page.locator('#checkout')).toBeVisible()
})

test('support link is shown only if configured', async ({ page, request }) => {
  const branding = await (await request.get('/api/branding')).json()
  await page.goto('/')
  const link = page.getByRole('link', { name: 'Поддержка в Telegram' })
  if (branding.supportTelegram) {
    await expect(link).toHaveAttribute('href', 'https://t.me/' + branding.supportTelegram)
    await expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  } else await expect(link).toHaveCount(0)
})
