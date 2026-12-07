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

    await expect(nav.locator('a .admin-nav-motion > svg')).toHaveCount(17)
    await expect(nav.locator('a[href="/admin/setup"]')).toBeVisible()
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
    expect(profileBox.x - sidebarBox.x).toBeCloseTo(10, 0)
    expect(sidebarBox.x + sidebarBox.width - profileBox.x - profileBox.width - 1).toBeCloseTo(10, 0)
    expect(sidebarBox.y + sidebarBox.height - profileBox.y - profileBox.height).toBeCloseTo(10, 0)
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
      const face = link.locator('.admin-nav-motion')
      const read = () => face.evaluate(el => {
        const box = el.getBoundingClientRect()
        const icon = el.querySelector('svg')!.getBoundingClientRect()
        const label = el.querySelector('.admin-nav-label')!.getBoundingClientRect()
        return { x: box.x, y: box.y, ix: icon.x, iy: icon.y, tx: label.x, ty: label.y }
      })
      const initial = await read()
      const linkBox = (await link.boundingBox())!
      await expect(nav.locator('[data-magnetic], [data-magnetic-group], [data-magnetic-motion]')).toHaveCount(0)
      for (const fraction of [.25, .75, .9]) {
        await page.mouse.move(linkBox.x + linkBox.width * fraction, linkBox.y + linkBox.height * .65)
        await face.evaluate(async () => {
          for (let i = 0; i < 12; i++) await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
        })
        expect(await read()).toEqual(initial)
        await expect(face).toHaveCSS('translate', 'none')
        await expect(face).toHaveCSS('transform', 'none')
        await expect(face).toHaveCSS('will-change', 'auto')
      }
      await expect(face).not.toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
      await page.mouse.move(0, 0)
      expect(await read()).toEqual(initial)
    }

    const card = page.locator('.stars-tariffs form')
    await expect(card).toHaveCSS('box-shadow', 'none')
    const toggle = card.getByRole('switch', { name: 'Тариф включён' })
    await expect(toggle).not.toBeChecked()
    await toggle.check()
    await expect(toggle).toBeChecked()
    const save = card.getByRole('button', { name: 'Сохранить тариф' })
    const readPanel = () => card.evaluate(el => {
      const style = getComputedStyle(el)
      return { background: style.backgroundColor, border: style.borderColor, shadow: style.boxShadow }
    })
    await page.mouse.move(0, 0)
    const originalPanel = await readPanel()
    await save.hover()
    await card.evaluate(async () => {
      for (let i = 0; i < 15; i++) await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
    })
    expect(await readPanel()).toEqual(originalPanel)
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
      await expect(nav.getByRole('link')).toHaveCount(17)
      if (collapsed) {
        const profile = page.locator('.admin-profile')
        await expect(profile).toHaveCSS('border-top-width', '0px')
        await expect(profile).toHaveCSS('padding-top', '0px')
        const squares = await page.locator('.admin-collapse, .admin-nav a, .admin-profile-action').evaluateAll(elements => elements.map(el => {
          const rect = el.getBoundingClientRect()
          return { width: rect.width, height: rect.height, center: rect.left + rect.width / 2 }
        }))
        expect(squares).toHaveLength(20)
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

test('admin login and read-only metrics stay static on hover', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/admin/login')
  const login = page.getByRole('button', { name: 'Войти', exact: true })
  await expect(login).toBeEnabled()
  const before = await login.boundingBox()
  await login.hover({ position: { x: 8, y: 8 } })
  await login.evaluate(async () => {
    for (let i = 0; i < 15; i++) await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
  })
  expect(await login.boundingBox()).toEqual(before)
  await expect(login).toHaveCSS('translate', 'none')
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/admin/overview', route => route.fulfill({ json: { accounts: 2, active_accounts: 2, active_sessions: 1, audit_events: 0, branding_revision: 1 } }))
  await page.route('**/api/admin/analytics?*', route => route.fulfill({ json: { start: '2026-01-01', end_exclusive: '2026-02-01', daily: [], funnel: { created: 0, checkout: 0, paid: 0, paid_test: 0, published: 0, opened: 0, accepted: 0, declined: 0, finished: 0 }, templates: [], active_creators: 0, live_minor: 0, test_minor: 0, live_refunded_minor: 0, test_refunded_minor: 0, live_paid: 0, test_paid: 0, creators: 0, pending: 0, review: 0, stars_xtr: 0, stars_paid: 0, stars_refunded_xtr: 0 } }))
  await page.goto('/admin')
  const metric = page.locator('.admin-metric').first()
  await expect(metric).toBeVisible()
  const read = () => metric.evaluate(el => {
    const state = (node: Element) => {
      const s = getComputedStyle(node)
      return [s.backgroundColor, s.borderColor, s.boxShadow, s.transform, s.translate]
    }
    return { metric: state(el), panel: state(el.closest('.editor-panel')!) }
  })
  await page.mouse.move(0, 0)
  const original = await read()
  await metric.hover()
  await metric.evaluate(async () => {
    for (let i = 0; i < 15; i++) await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
  })
  expect(await read()).toEqual(original)
})

for (const width of [320, 1280]) {
  test('consistent form controls and password visibility at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'own', login: 'admin', role: 'admin' } }))
    await page.route('**/api/admin/accounts?*', route => route.fulfill({ json: { total: 0, items: [] } }))
    await page.route('**/api/admin/creators?*', route => route.fulfill({ json: { total: 0, items: [] } }))
    await page.goto('/admin/accounts')
    const login = page.getByLabel('Новый логин', { exact: true })
    const password = page.getByLabel('Новый пароль', { exact: true })
    await expect(login).toHaveAttribute('placeholder', 'Например, admin')
    await expect(password).toHaveAttribute('placeholder', 'Не менее 12 символов')
    await expect(password).toHaveAttribute('type', 'password')
    await expect(password).toHaveAttribute('minlength', '12')
    await expect(password).toHaveAttribute('autocomplete', 'new-password')
    await password.fill('synthetic-password')
    const reveal = page.getByRole('button', { name: 'Показать новый пароль' })
    await reveal.click()
    await expect(password).toHaveAttribute('type', 'text')
    await expect(password).toHaveValue('synthetic-password')
    await expect(page.getByRole('button', { name: 'Скрыть новый пароль' })).toBeVisible()
    await login.focus()
    await expect(password).toHaveAttribute('type', 'password')
    await password.fill('')
    const dimensions = await login.evaluate(el => {
      const s = getComputedStyle(el)
      return [s.height, s.borderRadius, s.fontSize, s.fontWeight, s.backgroundColor]
    })
    expect(await password.evaluate(el => {
      const s = getComputedStyle(el)
      return [s.height, s.borderRadius, s.fontSize, s.fontWeight, s.backgroundColor]
    })).toEqual(dimensions)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await page.getByRole('link', { name: 'Пользователи', exact: true }).click()
    const search = page.getByLabel('UUID пользователя')
    await expect(search).toHaveAttribute('placeholder', 'Введите UUID или оставьте пустым')
    expect(await search.evaluate(el => {
      const s = getComputedStyle(el)
      return [s.height, s.borderRadius, s.fontSize, s.fontWeight, s.backgroundColor]
    })).toEqual(dimensions)
    await page.goto('/admin/login')
    const loginPassword = page.getByLabel('Пароль', { exact: true })
    await expect(loginPassword).toHaveAttribute('autocomplete', 'current-password')
    await loginPassword.fill('synthetic-password')
    await page.getByRole('button', { name: 'Показать пароль', exact: true }).click()
    await expect(loginPassword).toHaveAttribute('type', 'text')
    await page.getByRole('button', { name: 'Скрыть пароль', exact: true }).click()
    await expect(loginPassword).toHaveAttribute('type', 'password')
  })
}


for (const width of [320, 483, 799]) {
  test('mobile sidebar translates content without resizing at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
    await page.route('**/api/admin/payments/stars/tariffs', route => route.fulfill({ json: [{ product: 'publication', label: 'Публикация', amount_xtr: 50, enabled: true, revision: 1 }] }))
    await page.route('**/api/payments/stars/config', route => route.fulfill({ json: { currency: 'XTR', available: false, refunds_available: false, tariffs: [] } }))
    await page.goto('/admin/stars')
    const layout = page.locator('.admin-layout')
    const toggle = page.locator('.admin-collapse')
    await expect(layout).toHaveAttribute('data-collapsed', 'true')
    await expect(page.locator('.stars-tariffs form')).toBeVisible()
    const result = await toggle.evaluate(async button => {
      const main = document.querySelector('.admin-main')!
      const sidebar = document.querySelector('.admin-sidebar')!
      const panel = document.querySelector('.stars-tariffs form')!
      const read = () => {
        const m = main.getBoundingClientRect(), p = panel.getBoundingClientRect(), s = sidebar.getBoundingClientRect()
        return { x: m.x, width: m.width, height: m.height, panelWidth: p.width, panelHeight: p.height, panelOffset: p.x - m.x, sidebarRight: s.right, scrollWidth: document.documentElement.scrollWidth }
      }
      const initial = read()
      ;(button as HTMLButtonElement).click()
      const frames = []
      const start = performance.now()
      while (performance.now() - start < 360) {
        await new Promise<void>(resolve => requestAnimationFrame(() => resolve()))
        frames.push(read())
      }
      return { initial, frames }
    })
    for (const frame of result.frames) {
      for (const key of ['width', 'height', 'panelWidth', 'panelHeight', 'panelOffset'] as const) {
        expect(frame[key]).toBeCloseTo(result.initial[key], 1)
      }
      expect(Math.abs(frame.x - frame.sidebarRight)).toBeLessThanOrEqual(1)
      expect(frame.scrollWidth).toBeLessThanOrEqual(width)
    }
    const last = result.frames.at(-1)!
    expect(last.x - result.initial.x).toBeCloseTo(184, 0)
    await expect(page.locator('.admin-main')).toHaveAttribute('inert', '')
    await page.mouse.click(width - 10, 40)
    await expect(layout).toHaveAttribute('data-collapsed', 'true')
    await expect.poll(async () => (await page.locator('.admin-main').boundingBox())!.x).toBeCloseTo(result.initial.x, 0)
    await expect(page.locator('.admin-main')).not.toHaveAttribute('inert', '')
    expect((await page.locator('.admin-main').boundingBox())!.width).toBeCloseTo(result.initial.width, 1)
  })
}
