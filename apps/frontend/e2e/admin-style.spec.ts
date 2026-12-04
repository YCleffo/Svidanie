import { expect, test } from '@playwright/test'

for (const width of [320, 800, 1280]) {
  test('admin navigation and tariff controls stay compact at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
    const tariff = { product: 'publication', label: 'Публикация', amount_xtr: 50, enabled: false, revision: 1 }
    await page.route('**/api/admin/payments/stars/tariffs', route => route.fulfill({ json: [tariff] }))
    await page.route('**/api/payments/stars/config', route => route.fulfill({ json: { currency: 'XTR', available: false, refunds_available: false, tariffs: [tariff] } }))
    await page.route('**/api/admin/payments/stars/tariffs/publication', async route => {
      const body = route.request().postDataJSON()
      expect(body.enabled).toBe(true)
      await route.fulfill({ json: { ...tariff, ...body, revision: 2 } })
    })
    await page.goto('/admin/stars')
    const nav = page.getByRole('navigation', { name: 'Разделы управления' })
    const layout = page.locator('.admin-layout')
    const sidebarToggle = page.locator('.admin-collapse')
    const main = page.locator('.admin-main')
    const mobile = width < 800
    await expect(layout).toHaveAttribute('data-collapsed', String(mobile))
    const initialX = (await main.boundingBox())!.x
    if (mobile) {
      await expect(page.locator('.admin-brand .brand-icon')).toHaveCSS('width', '38px')
      await sidebarToggle.click()
      await expect(layout).toHaveAttribute('data-collapsed', 'false')
      await expect.poll(async () => (await main.boundingBox())!.x).toBeGreaterThan(initialX + 100)
      await expect(main).toHaveAttribute('inert', '')
    }
    await expect(page.locator('.admin-brand .brand-icon')).toHaveCSS('width', '88px')

    await expect(nav.locator('a .admin-nav-motion > svg')).toHaveCount(15)
    if (width >= 800) {
      await expect(nav).toHaveCSS('scrollbar-width', 'auto')
      await expect(nav).toHaveCSS('scrollbar-color', 'auto')
      const scrollbar = await nav.evaluate(el => {
        const thumb = getComputedStyle(el, '::-webkit-scrollbar-thumb')
        const probe = document.createElement('span')
        probe.style.color = 'var(--brand-primary)'
        el.append(probe)
        const accent = getComputedStyle(probe).color
        probe.remove()
        return { background: thumb.backgroundColor, accent, radius: thumb.borderRadius, button: getComputedStyle(el, '::-webkit-scrollbar-button').display }
      })
      expect(scrollbar.background).toBe(scrollbar.accent)
      expect(scrollbar.radius).toBe('999px')
      expect(scrollbar.button).toBe('none')
      await expect.poll(() => nav.evaluate(el => el.scrollHeight - el.clientHeight)).toBeLessThanOrEqual(1)
    }

    for (const icon of await nav.locator('a .admin-nav-motion > svg').all()) {
      await expect(icon).toHaveCSS('width', '19px')
      await expect(icon).toHaveCSS('height', '19px')
    }
    await expect(page.locator('.admin-profile')).toContainText('test-admin')
    const sidebar = page.locator('.admin-sidebar')
    const footer = sidebar.locator('.admin-sidebar-actions')
    const profile = footer.locator('.admin-profile')
    const external = footer.getByRole('link', { name: 'На сайт' })
    const logout = footer.getByRole('button', { name: 'Выйти' })
    const sidebarBox = (await sidebar.boundingBox())!
    const footerBox = (await footer.boundingBox())!
    const profileBox = (await profile.boundingBox())!
    const externalBox = (await external.boundingBox())!
    const logoutBox = (await logout.boundingBox())!
    expect(profileBox.height).toBeLessThanOrEqual(56)
    expect(profileBox.width).toBeCloseTo(footerBox.width, 0)
    for (const box of [profileBox, externalBox, logoutBox]) {
      expect(box.x).toBeGreaterThanOrEqual(footerBox.x - 1)
      expect(box.x + box.width).toBeLessThanOrEqual(footerBox.x + footerBox.width + 1)
      expect(box.x + box.width).toBeLessThanOrEqual(sidebarBox.x + sidebarBox.width)
    }
    expect(externalBox.width).toBe(44)
    expect(logoutBox.width).toBe(44)
    expect(Math.abs(externalBox.y - logoutBox.y)).toBeLessThan(1)
    expect(logoutBox.x).toBeGreaterThanOrEqual(externalBox.x + externalBox.width)
    await expect(profile.locator('svg')).toHaveCount(2)
    if (width >= 800) expect(logoutBox.y + logoutBox.height).toBeLessThanOrEqual(sidebarBox.y + sidebarBox.height)


    await sidebarToggle.click()
    await expect(layout).toHaveAttribute('data-collapsed', 'true')
    await expect(page.locator('.admin-brand .brand-icon')).toHaveCSS('width', '38px')
    await expect.poll(async () => (await main.boundingBox())!.x).toBeCloseTo(68, 0)
    await expect(nav.getByRole('link', { name: 'Обзор', exact: true })).toBeVisible()
    await expect(main).not.toHaveAttribute('inert', '')
    await expect.poll(() => nav.evaluate(el => el.scrollHeight - el.clientHeight)).toBeLessThanOrEqual(1)
    if (!mobile) {
      await sidebarToggle.click()
      await expect(layout).toHaveAttribute('data-collapsed', 'false')
      await expect.poll(async () => (await main.boundingBox())!.x).toBeCloseTo(initialX, 0)
      const link = nav.getByRole('link', { name: 'Обзор', exact: true })
      const linkBox = (await link.boundingBox())!
      const face = link.locator('.admin-nav-motion')
      const initial = await face.evaluate(el => {
        const box = el.getBoundingClientRect()
        const icon = el.querySelector('svg')!.getBoundingClientRect()
        const label = el.querySelector('.admin-nav-label')!.getBoundingClientRect()
        return { x: box.x, y: box.y, ix: icon.x, iy: icon.y, tx: label.x, ty: label.y }
      })
      await page.mouse.move(linkBox.x + linkBox.width * .75, linkBox.y + linkBox.height * .65)
      await expect.poll(async () => (await face.boundingBox())!.x - initial.x).toBeGreaterThan(.5)
      await expect(face).not.toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
      await expect(link).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
      await expect(face).toHaveCSS('translate', 'none')
      await expect(face).not.toHaveCSS('transform', 'matrix(1, 0, 0, 1, 0, 0)')
      await expect(face).toHaveCSS('will-change', 'transform')
      const samples = await face.evaluate(async el => {
        const frames = []
        for (let i = 0; i < 12; i++) {
          await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
          const box = el.getBoundingClientRect()
          const icon = el.querySelector('svg')!.getBoundingClientRect()
          const label = el.querySelector('.admin-nav-label')!.getBoundingClientRect()
          frames.push({ x: box.x, y: box.y, ix: icon.x, iy: icon.y, tx: label.x, ty: label.y })
        }
        return frames
      })
      expect(samples.some(sample => {
        const dx = sample.x - initial.x
        return Math.abs(dx - Math.round(dx)) > .05
      })).toBe(true)
      for (const sample of samples) {
        expect(sample.ix - initial.ix).toBeCloseTo(sample.x - initial.x, 2)
        expect(sample.iy - initial.iy).toBeCloseTo(sample.y - initial.y, 2)
        expect(sample.tx - initial.tx).toBeCloseTo(sample.x - initial.x, 2)
        expect(sample.ty - initial.ty).toBeCloseTo(sample.y - initial.y, 2)
      }
      await expect.poll(() => face.evaluate(el => {
        const r = el.getBoundingClientRect()
        const dpr = window.devicePixelRatio
        return Math.max(...[r.x, r.y].map(v => Math.abs(v * dpr - Math.round(v * dpr))))
      })).toBeLessThan(.015)
      expect((await link.boundingBox())!.x).toBeCloseTo(linkBox.x, 3)
      await page.mouse.move(0, 0)
      await expect(face).toHaveCSS('will-change', 'auto')
      await expect.poll(async () => Math.abs((await face.boundingBox())!.x - initial.x)).toBeLessThan(.01)
      await expect.poll(async () => Math.abs((await face.boundingBox())!.y - initial.y)).toBeLessThan(.01)
      await expect(face).toHaveCSS('translate', 'none')
    }

    const card = page.locator('.stars-tariffs form')
    await expect(card).toHaveCSS('box-shadow', 'none')
    const toggle = card.getByRole('switch', { name: 'Тариф включён' })
    await expect(toggle).not.toBeChecked()
    await toggle.check()
    await expect(toggle).toBeChecked()
    const save = card.getByRole('button', { name: 'Сохранить тариф' })
    await save.hover()
    await expect(save).toHaveCSS('box-shadow', 'none')
    await expect(save).toHaveCSS('translate', 'none')
    await save.click()
    await expect(page.getByText('Тариф сохранён.')).toBeVisible()
    await expect(page.getByText('Приём оплаты отключён.', { exact: false })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}


for (const viewport of [{ width: 320, height: 720 }, { width: 390, height: 844 }, { width: 1280, height: 720 }, { width: 1280, height: 900 }]) {
  test('sidebar fits without scrolling or logo overlap at ' + viewport.width + 'x' + viewport.height, async ({ page }) => {
    await page.setViewportSize(viewport)
    await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
    await page.route('**/api/admin/payments/stars/tariffs', route => route.fulfill({ json: [] }))
    await page.route('**/api/payments/stars/config', route => route.fulfill({ json: { currency: 'XTR', available: false, refunds_available: false, tariffs: [] } }))
    await page.goto('/admin/stars')
    const layout = page.locator('.admin-layout')
    const toggle = page.locator('.admin-collapse')
    const nav = page.locator('.admin-nav')
    const logo = page.locator('.admin-brand .brand-icon')
    await expect(layout).toHaveAttribute('data-collapsed', String(viewport.width < 800))
    for (let i = 0; i < 2; i++) {
      const collapsed = await layout.getAttribute('data-collapsed') === 'true'
      await expect.poll(async () => (await page.locator('.admin-sidebar').boundingBox())!.width).toBeCloseTo(collapsed ? 68 : 252, 0)

      await expect(logo).toHaveCSS('width', collapsed ? '38px' : viewport.height <= 760 ? '64px' : '88px')
      await expect.poll(() => nav.evaluate(el => el.scrollHeight - el.clientHeight)).toBeLessThanOrEqual(1)
      const boxes = await page.evaluate(() => {
        const rect = (selector: string) => document.querySelector(selector)!.getBoundingClientRect()
        const nav = rect('.admin-nav'), logo = rect('.admin-brand .brand-icon'), toggle = rect('.admin-collapse'), footer = rect('.admin-sidebar-actions')
        const first = rect('.admin-nav a:first-child'), last = rect('.admin-nav a:last-child')
        return { logoTop: logo.top, toggleBottom: toggle.bottom, navTop: nav.top, navBottom: nav.bottom, firstTop: first.top, lastBottom: last.bottom, footerTop: footer.top, footerBottom: footer.bottom }
      })
      expect(boxes.logoTop).toBeGreaterThanOrEqual(boxes.toggleBottom)
      expect(boxes.firstTop).toBeGreaterThanOrEqual(boxes.navTop - 1)
      expect(boxes.lastBottom).toBeLessThanOrEqual(boxes.navBottom + 1)
      expect(boxes.lastBottom).toBeLessThanOrEqual(boxes.footerTop)
      expect(boxes.footerBottom).toBeLessThanOrEqual(viewport.height + 1)
      await expect(nav.getByRole('link')).toHaveCount(15)
      if (collapsed) {
        const profile = page.locator('.admin-profile')
        await expect(profile).toHaveCSS('border-top-width', '0px')
        await expect(profile).toHaveCSS('padding-top', '0px')
        const squares = await page.locator('.admin-collapse, .admin-nav a, .admin-profile-action').evaluateAll(elements => elements.map(el => {
          const rect = el.getBoundingClientRect()
          return { width: rect.width, height: rect.height, center: rect.left + rect.width / 2 }
        }))
        expect(squares).toHaveLength(18)
        for (const square of squares) {
          expect(Math.abs(square.width - square.height)).toBeLessThanOrEqual(.1)
          expect(Math.abs(square.width - squares[0]!.width)).toBeLessThanOrEqual(.1)
          expect(Math.abs(square.center - squares[0]!.center)).toBeLessThanOrEqual(1)
        }
      }

      await expect(toggle).toHaveCSS('place-self', 'center start')
      const motion = await toggle.evaluate(async (button) => {
        const arrow = button.querySelector('svg')!
        const firstLink = document.querySelector('.admin-nav a')!
        const read = () => {
          const rect = button.getBoundingClientRect()
          return { x: rect.x, y: rect.y, width: rect.width, height: rect.height,
            navY: firstLink.getBoundingClientRect().y, navHeight: firstLink.getBoundingClientRect().height,
            rotate: getComputedStyle(arrow).rotate }
        }
        const initial = read()
        ;(button as HTMLButtonElement).click()
        const samples = [read()]
        const start = performance.now()
        while (performance.now() - start < 380) {
          await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
          samples.push(read())
        }
        return { initial, samples, sameButton: button.isConnected && button === document.querySelector('.admin-collapse'), sameArrow: arrow === button.querySelector('svg') }
      })
      expect(motion.sameButton).toBe(true)
      expect(motion.sameArrow).toBe(true)
      for (const sample of motion.samples) {
        for (const key of ['x', 'y', 'width', 'height', 'navHeight'] as const)
          expect(Math.abs(sample[key] - motion.initial[key])).toBeLessThanOrEqual(.1)
      }
      expect(motion.samples.at(-1)!.rotate).toBe(collapsed ? '0deg' : '180deg')
      expect(Math.abs(motion.samples[0]!.navY - motion.initial.navY)).toBeLessThanOrEqual(1)
      await expect(layout).toHaveAttribute('data-collapsed', String(!collapsed))
    }
    await page.setViewportSize({ width: viewport.width, height: 420 })
    await expect.poll(() => nav.evaluate(el => el.scrollHeight - el.clientHeight)).toBeGreaterThan(0)
    await nav.locator('a').last().scrollIntoViewIfNeeded()
    await expect(nav.locator('a').last()).toBeInViewport()
  })
}
