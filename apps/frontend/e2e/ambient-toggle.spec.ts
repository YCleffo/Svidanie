import { expect, test } from '@playwright/test'

test('ambient controls have flat accent feedback without shadows or borders', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/constructor?category=meeting')
  await expect(page.locator('.ambient-toggle')).toHaveCount(0)
  await page.goto('/')
  const controls = page.locator('.ambient-toggle:visible')
  await expect(controls.first()).toBeVisible()
  await expect(controls).toHaveCount(1)
  for (const control of await controls.all()) {
    await control.scrollIntoViewIfNeeded()
    await page.mouse.move(0, 0)
    await expect(control).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
    const idle = await control.evaluate(el => {
      const css = getComputedStyle(el)
      return { color: css.color, shadow: css.boxShadow, width: el.clientWidth, height: el.clientHeight }
    })
    await control.hover()
    expect(idle.shadow).toBe('none')
    await expect(control).toHaveCSS('box-shadow', 'none')
    await expect(control).not.toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
    await page.mouse.down()
    await expect(control).toHaveCSS('box-shadow', 'none')
    await page.mouse.move(0, 0)
    await page.mouse.up()
    await control.hover()
    await expect(control).toHaveCSS('color', idle.color)
    await expect(control).toHaveCSS('border-top-width', '0px')
    expect(await control.evaluate(el => ({ width: el.clientWidth, height: el.clientHeight }))).toEqual({ width: idle.width, height: idle.height })
    await page.mouse.move(0, 0)
    await expect(control).toHaveCSS('box-shadow', 'none')
    await expect(control).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
    await control.focus()
    await page.keyboard.press('Tab')
    await page.keyboard.press('Shift+Tab')
    await expect(control).toBeFocused()
    await expect(control).toHaveCSS('outline-style', 'solid')
  }
})

test('touch highlight is transparent on controls and nested elements', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ baseURL, viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })
  try {
    const page = await context.newPage()
    await page.goto('/')
    const colors = await page.locator('button, a, button span, a svg, [role=button], label').evaluateAll(nodes =>
      nodes.map(node => getComputedStyle(node).getPropertyValue('-webkit-tap-highlight-color')))
    expect(colors.length).toBeGreaterThan(0)
    expect(colors.every(color => color === 'rgba(0, 0, 0, 0)')).toBe(true)
  } finally { await context.close() }
})
