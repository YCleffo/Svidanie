import { expect, test } from '@playwright/test'

test('Loventra name, bundled logo and metadata are served', async ({ page, request }) => {
  const branding = await (await request.get('/api/branding')).json()
  expect(branding).toMatchObject({ name: 'Loventra', logoUrl: '/brand/loventra.svg', faviconUrl: '/brand/loventra.svg', seoTitle: 'Loventra' })
  const asset = await request.get(branding.logoUrl)
  expect(asset.ok()).toBeTruthy()
  expect(asset.headers()['content-type']).toContain('image/svg+xml')
  for (const width of [320, 390, 1280]) {
    await page.setViewportSize({ width, height: 844 })
    await page.goto('/')
    await expect(page).toHaveTitle('Loventra')
    const wordmark = page.locator('.site-header .brand-name')
    await expect(wordmark).toHaveText('Loventra')
    await expect(wordmark).toHaveCSS('font-family', /Fredoka Variable/)
    await expect(wordmark).toHaveCSS('color', 'rgb(169, 77, 104)')
    expect(await page.evaluate(async () => (await document.fonts.load('550 28px "Fredoka Variable"', 'Loventra')).length)).toBeGreaterThan(0)
    const logo = page.locator('.site-header img.brand-icon')
    await expect(logo).toBeVisible()
    const fits = await page.evaluate(async () => {
      const source = await (await fetch('/brand/loventra.svg')).text()
      const svg = new DOMParser().parseFromString(source, 'image/svg+xml').documentElement
      const element = document.importNode(svg, true) as unknown as SVGSVGElement
      Object.assign(element.style, { position: 'absolute', visibility: 'hidden', width: '100px', height: '100px' })
      document.body.append(element)
      try {
        const bounds = element.querySelector<SVGGElement>('#symbol')!.getBBox()
        const scale = element.querySelector<SVGGElement>('#symbol')!.transform.baseVal.getItem(0).matrix.a
        const view = element.viewBox.baseVal
        return bounds.x * scale > view.x && bounds.y * scale > view.y && (bounds.x + bounds.width) * scale < view.x + view.width && (bounds.y + bounds.height) * scale < view.y + view.height
      } finally { element.remove() }
    })
    expect(fits).toBe(true)
    await expect.poll(() => logo.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0)
    await expect(page.locator('link[rel="icon"]')).toHaveAttribute('href', '/brand/loventra.svg')
    await expect(page.locator('meta[property="og:site_name"]')).toHaveAttribute('content', 'Loventra')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
  await page.goto('/constructor')
  await expect(page.locator('.site-header .brand-name')).toHaveText('Loventra')
  await page.goto('/admin/login')
  await expect(page).toHaveTitle(/Loventra/)
  await expect(page.locator('.brand')).toContainText('Loventra')
})
