import { expect, test } from '@playwright/test'

test('minimal header opens the account from landing and constructor', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 844 })
  await page.goto('/')
  const landingAccount = page.locator('.site-header').getByRole('link', { name: /кабинет/i })
  await expect(landingAccount).toBeVisible()
  await expect(landingAccount).toHaveAttribute('href', '/account')
  await page.goto('/constructor')
  const constructorAccount = page.locator('.constructor-header').getByRole('link', { name: /кабинет/i })
  await expect(constructorAccount).toBeVisible()
  await expect(constructorAccount).toHaveAttribute('href', '/account')
  await constructorAccount.click()
  await expect(page).toHaveURL(/\/account$/)
  await expect(page.getByRole('heading', { name: 'Личный кабинет' })).toBeVisible()
})

test('Lovrenta name, bundled logo and metadata are served', async ({ page, request }) => {
  const branding = await (await request.get('/api/branding')).json()
  expect(branding).toMatchObject({ name: 'Lovrenta', logoUrl: '/brand/Lovrenta-transparent.svg', faviconUrl: '/brand/Lovrenta-transparent.svg', seoTitle: 'Lovrenta' })
  const asset = await request.get(branding.logoUrl)
  expect(asset.ok()).toBeTruthy()
  expect(asset.headers()['content-type']).toContain('image/svg+xml')
  const legacyAsset = await request.get('/brand/loventra.svg', { maxRedirects: 0 })
  expect(legacyAsset.status()).toBe(308)
  expect(legacyAsset.headers().location).toBe(branding.logoUrl)
  for (const width of [320, 390, 1280]) {
    await page.setViewportSize({ width, height: 844 })
    await page.goto('/')
    await expect(page).toHaveTitle('Lovrenta')
    await expect(page.locator('.landing-page')).toHaveCSS('background-image', /paper-texture\.svg/)
    await expect(page.locator('.site-header .brand-name')).toHaveCount(0)
    const logo = page.locator('.site-header img.brand-icon')
    await expect(logo).toBeVisible()
    await expect(logo).toHaveAttribute('alt', 'Lovrenta')
    const box = (await logo.boundingBox())!
    expect(box.width).toBeGreaterThanOrEqual(96)
    expect(Math.abs(box.x + box.width / 2 - width / 2)).toBeLessThan(1)

    const fits = await page.evaluate(async () => {
      const source = await (await fetch('/brand/Lovrenta-transparent.svg')).text()
      const svg = new DOMParser().parseFromString(source, 'image/svg+xml').documentElement
      const element = document.importNode(svg, true) as unknown as SVGSVGElement
      Object.assign(element.style, { position: 'absolute', visibility: 'hidden', width: '100px', height: '100px' })
      document.body.append(element)
      try {
        const bounds = element.getBBox()
        const view = element.viewBox.baseVal
        return bounds.width > 0 && bounds.height > 0 && bounds.x >= view.x - 1 && bounds.y >= view.y - 1 && bounds.x + bounds.width <= view.x + view.width + 1 && bounds.y + bounds.height <= view.y + view.height + 1
      } finally { element.remove() }
    })
    expect(fits).toBe(true)
    await expect.poll(() => logo.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0)
    await expect(page.locator('link[rel="icon"]')).toHaveAttribute('href', '/brand/Lovrenta-transparent.svg')
    await expect(page.locator('meta[property="og:site_name"]')).toHaveAttribute('content', 'Lovrenta')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
  await page.goto('/constructor')
  await expect(page.getByRole('main', { name: 'Конструктор открыток' })).toBeVisible()
  await expect(page.getByRole('heading', { level: 1 })).toHaveCount(0)
  await expect(page.getByText('Создайте послание', { exact: true })).toHaveCount(0)
  await expect(page.getByText('Автосохранение в этой вкладке', { exact: true })).toHaveCount(0)
  await expect(page.getByRole('switch', { name: 'Сохранять на устройстве' })).toHaveCount(0)
  await page.setViewportSize({ width: 320, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)

  await expect(page.locator('.constructor-shell > .back-link')).toHaveCount(0)
  await expect(page.locator('.constructor-shell > .section-heading > .eyebrow')).toHaveCount(0)
  await expect(page.locator('.occasion-constructor')).toHaveCSS('background-image', /paper-texture\.svg/)
  await expect(page.locator('.site-header .brand')).toHaveAttribute('href', '/')
  expect((await request.get('/brand/paper-texture.svg')).ok()).toBeTruthy()
  await expect(page.locator('.site-header .brand-name')).toHaveCount(0)
  await expect(page.locator('.site-header img.brand-icon')).toHaveAttribute('alt', 'Lovrenta')
  await page.goto('/admin/login')
  await expect(page).toHaveTitle(/Lovrenta/)
  await expect(page.locator('.brand img')).toHaveAttribute('alt', 'Lovrenta')
  await expect(page.locator('.brand .brand-name')).toHaveCount(0)
})
