import { expect, test } from '@playwright/test'

test('choice borders interpolate on hover and selection without changing geometry', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/constructor?category=meeting')
  for (const selector of ['.theme-button', '.option-button', '.template-style', '.ambient-option']) {
    const choice = page.locator(selector + '[aria-pressed="false"]').first()
    await choice.scrollIntoViewIfNeeded()
    await page.mouse.move(0, 0)
    await expect(choice).toHaveCSS('transition-duration', '0.26s, 0.26s, 0.26s, 0.26s')
    const initial = await choice.evaluate(el => ({ color: getComputedStyle(el).borderTopColor, width: el.clientWidth, height: el.clientHeight }))
    await choice.hover()
    const transition = await choice.evaluate(el => {
      const animation = el.getAnimations().find(a => a instanceof CSSTransition && a.transitionProperty === 'border-top-color')
      if (!animation?.effect) return null
      animation.pause()
      const duration = Number(animation.effect.getComputedTiming().duration)
      animation.currentTime = 0
      const start = getComputedStyle(el).borderTopColor
      animation.currentTime = duration / 2
      const middle = getComputedStyle(el).borderTopColor
      animation.currentTime = duration
      const end = getComputedStyle(el).borderTopColor
      animation.play()
      return { start, middle, end }
    })
    expect(transition).not.toBeNull()
    expect(transition!.start).not.toBe(transition!.end)
    expect(transition!.middle).not.toBe(transition!.start)
    expect(transition!.middle).not.toBe(transition!.end)
    await expect(choice).not.toHaveCSS('border-top-color', initial.color)
    expect(await choice.evaluate(el => ({ width: el.clientWidth, height: el.clientHeight }))).toEqual({ width: initial.width, height: initial.height })
    await page.mouse.move(0, 0)
    await expect(choice).toHaveCSS('border-top-color', initial.color)
  }
  const theme = page.locator('.theme-button[aria-pressed="false"]').first()
  await theme.click()
  await expect(page.locator('.theme-button[aria-pressed="true"]')).toHaveCSS('border-top-width', '1px')
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(page.locator('.theme-button').first()).toHaveCSS('transition-duration', '0s')
})