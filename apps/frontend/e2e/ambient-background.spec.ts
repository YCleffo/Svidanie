import { openRecipientOpening, openScenarioPreview } from './constructor-preview'
import { openMobilePreview, closeMobilePreview } from './helpers/mobile-preview'
import { expect, test } from '@playwright/test'

for (const width of [320, 390, 430, 1280, 1920]) {
  test('ambient background at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    const errors: string[] = []
    page.on('pageerror', error => errors.push(error.message))
    await page.goto('/constructor')
    const layer = page.locator('.ambient-layer--page')
    await page.getByRole('button', { name: 'Свидание', exact: true }).click()
    await page.getByRole('button', { name: 'Снег', exact: true }).click()
    await expect(layer).toHaveAttribute('data-effect', 'snow')
    await expect(layer.locator('.ambient-particle')).toHaveCount(width <= 640 ? 12 : 20)
    const particle = layer.locator('.ambient-particle').first()
    await expect(particle).toHaveCSS('animation-name', 'ambient-snow')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await page.getByRole('button', { name: 'Назад к эффектам' }).click()
    await page.getByRole('button', { name: 'Сердечки', exact: true }).click()
    await expect(layer).toHaveAttribute('data-effect', 'hearts')
    await openMobilePreview(page)
    await expect(page.getByRole('button', { name: 'Отключить эффекты' })).toHaveCount(0)
    await closeMobilePreview(page)
    await page.evaluate(() => localStorage.setItem('ambient-disabled', '1'))
    await page.reload()
    await expect(layer).toHaveAttribute('data-paused', 'true')
    await expect(layer).toHaveCSS('opacity', '0')
    await expect(layer.locator('.ambient-particle').first()).toHaveCSS('animation-play-state', 'paused')
    await page.evaluate(() => localStorage.removeItem('ambient-disabled'))
    await page.reload()
    await expect(layer).toHaveCSS('opacity', '1')
    await expect(layer).toHaveAttribute('data-paused', 'false')
    await page.getByRole('button', { name: 'Далее' }).click()
    await expect(layer).toHaveAttribute('data-effect', 'hearts')
    await page.getByRole('button', { name: 'Далее' }).click()
    await openScenarioPreview(page)
    const preview = page.getByRole('region', { name: 'Сценарий получателя' })
    await expect(preview.locator(':scope > .ambient-layer')).toHaveAttribute('data-effect', 'hearts')
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await expect(layer).toBeHidden()
    expect(errors).toEqual([])
  })
}
test('holiday backgrounds follow the template', async ({ page }) => {
  await page.goto('/constructor')
  const layer = page.locator('.ambient-layer--page')
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await expect(layer).toHaveAttribute('data-effect', 'confetti')
  await page.getByRole('button', { name: '8 Марта', exact: true }).click()
  await expect(layer).toHaveAttribute('data-effect', 'petals')
})

test('ambient settings, persistent pause and greeting fountain', async ({ page }) => {
  await page.goto('/constructor')
  const layer = page.locator('.ambient-layer--page')
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await page.getByRole('button', { name: 'Конфетти', exact: true }).click()
  await page.getByRole('group', { name: 'Интенсивность' }).getByRole('radio', { name: 'Много' }).check()
  await expect(layer.locator('.ambient-particle')).toHaveCount(30)
  await page.locator('.ambient-editor').getByRole('button', { name: 'Холодная', exact: true }).click()
  await expect(layer.locator('.ambient-particle').first()).toHaveCSS('color', 'rgb(131, 189, 225)')
  await page.evaluate(() => localStorage.setItem('ambient-disabled', '1'))
  await page.reload()
  await expect(layer).toHaveAttribute('data-paused', 'true')
  await page.evaluate(() => localStorage.removeItem('ambient-disabled'))
  await page.reload()
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await page.getByRole('button', { name: 'Далее' }).click()
  await page.getByRole('button', { name: 'Далее' }).click()
  await openScenarioPreview(page)
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  await openRecipientOpening(preview)
  await expect(preview.locator('.ambient-burst')).toHaveCount(1)
  await expect(preview.locator('.ambient-burst')).toHaveCount(0)
  await preview.getByRole('button', { name: 'Продолжить' }).click()
  await preview.getByRole('button', { name: 'Открыть сюрприз' }).click()
  await preview.getByRole('button', { name: 'Завершить' }).click()
  await expect(preview.locator('.ambient-burst--fountain')).toHaveCount(1)
  await expect(preview.locator('.ambient-burst')).toHaveCount(0)
})

test('particles actually move inside the measured viewport and card', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'Свидание', exact: true }).click()
  const layer = page.locator('.ambient-layer--page')
  await expect(layer).toHaveAttribute('data-effect', 'snow')
  await expect(layer).toHaveAttribute('data-paused', 'false')
  await expect.poll(async () => layer.evaluate(node => parseFloat(node.style.getPropertyValue('--ambient-travel')))).toBeGreaterThan(700)
  const particle = layer.locator('.ambient-particle').first()
  // Seek the actual browser animation: bounding boxes must move downward
  // and the particle must be visible within its layer during the cycle.
  const movement = await particle.evaluate(node => {
    const animation = node.getAnimations()[0]!
    const duration = Number(animation.effect!.getComputedTiming().duration)
    const delay = Number(animation.effect!.getTiming().delay)
    animation.pause()
    animation.currentTime = duration * .25 + delay
    const first = node.getBoundingClientRect().top
    animation.currentTime = duration * .65 + delay
    const second = node.getBoundingClientRect().top
    const opacity = Number(getComputedStyle(node).opacity)
    const layer = node.parentElement!.getBoundingClientRect()
    animation.play()
    return { delta: second - first, visible: second > layer.top && second < layer.bottom && opacity > .1 }
  })
  expect(movement.delta).toBeGreaterThan(200)
  expect(movement.visible).toBe(true)
  await page.getByRole('button', { name: '8 Марта', exact: true }).click()
  await page.getByRole('button', { name: 'Цветы', exact: true }).click()
  await expect(layer).toHaveAttribute('data-effect', 'flowers')
  await expect(layer.locator('.ambient-particle')).toHaveCount(4)
  const flower = layer.locator('.ambient-particle').first()
  expect(await flower.evaluate(node => parseFloat(getComputedStyle(node).width))).toBeGreaterThanOrEqual(36)
  await openMobilePreview(page)
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
  const cardLayer = page.locator('.invitation-card > .ambient-layer')
  await expect(cardLayer).toHaveAttribute('data-effect', 'flowers')
  await expect.poll(async () => cardLayer.evaluate(node => parseFloat(node.style.getPropertyValue('--ambient-travel')))).toBeGreaterThan(200)
  expect(await cardLayer.evaluate(node => node.clientHeight)).toBeLessThan(844)
  await expect(layer).toHaveCSS('pointer-events', 'none')
})

test('all available effects animate in constructor and card; holiday stage does not cover particles', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/constructor')
  const pageLayer = page.locator('.ambient-layer--page')
  for (const occasion of ['Свидание', 'День рождения', '8 Марта', 'Новый год']) {
    await page.getByRole('button', { name: occasion, exact: true }).click()
    const editor = page.locator('.ambient-editor')
    if (await editor.getByRole('button', { name: 'Назад к эффектам' }).count()) await editor.getByRole('button', { name: 'Назад к эффектам' }).click()
    const effects = await editor.locator('[data-effect-option]').evaluateAll(nodes => nodes.map(node => node.getAttribute('data-effect-option')!))
    for (const effect of effects) {
      if (await editor.getByRole('button', { name: 'Назад к эффектам' }).count()) await editor.getByRole('button', { name: 'Назад к эффектам' }).click()
      const option = editor.locator('[data-effect-option="' + effect + '"]')
      await option.click()
      await expect(pageLayer).toHaveAttribute('data-effect', effect!)
      if (effect === 'none') {
        await expect(pageLayer.locator('.ambient-particle')).toHaveCount(0)
        continue
      }
      const particle = pageLayer.locator('.ambient-particle').first()
      const movement = await particle.evaluate(node => {
        const animation = node.getAnimations()[0]!
        const duration = Number(animation.effect!.getComputedTiming().duration)
        const delay = Number(animation.effect!.getTiming().delay)
        animation.pause()
        animation.currentTime = duration * .25 + delay
        const before = getComputedStyle(node).transform
        animation.currentTime = duration * .5 + delay
        const after = getComputedStyle(node).transform
        const rect = node.getBoundingClientRect()
        const layer = node.parentElement!.getBoundingClientRect()
        const visible = rect.bottom > layer.top && rect.top < layer.bottom && Number(getComputedStyle(node).opacity) > .05
        animation.play()
        return { moves: before !== after, visible }
      })
      expect(movement, effect!).toEqual({ moves: true, visible: true })
      const mode = page.getByRole('group', { name: 'Режим предпросмотра' })
      await mode.getByRole('radio', { name: 'Открытка', exact: true }).check()
      await expect(page.locator('.invitation-card > .ambient-layer')).toHaveAttribute('data-effect', effect!)
      await mode.getByRole('radio', { name: 'Сценарий', exact: true }).check()
    }
  }
  await page.getByRole('button', { name: '8 Марта', exact: true }).click()
  if (await page.getByRole('button', { name: 'Назад к эффектам' }).count()) await page.getByRole('button', { name: 'Назад к эффектам' }).click()
  await page.getByRole('button', { name: 'Искры', exact: true }).click()
  const stage = page.locator('.recipient-stage[data-step="opening"]')
  await expect(stage.locator(':scope > .ambient-layer')).toHaveCount(0)
  await expect(stage).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)')
  const layer = page.locator('#recipient-preview .recipient-experience > .ambient-layer')
  await expect(layer).toHaveAttribute('data-effect', 'sparkles')
  await expect(layer.locator('.ambient-particle').first()).toHaveCSS('animation-name', 'ambient-sparkle')
  await expect(layer).toHaveAttribute('data-paused', 'false')
  await page.evaluate(() => localStorage.setItem('ambient-disabled', '1'))
  await page.reload()
  await expect(layer).toHaveAttribute('data-paused', 'true')
  await expect(layer).toHaveCSS('opacity', '0')
})


test('sparkles reserve separate footprints and envelope emits paper confetti', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/constructor?category=meeting')
  const editor = page.locator('.ambient-editor')
  await editor.getByRole('button', { name: 'Искры', exact: true }).click()
  await editor.getByRole('group', { name: 'Интенсивность' }).getByRole('radio', { name: 'Много' }).check()
  const layer = page.locator('.ambient-layer--page')
  await expect(layer).toHaveAttribute('data-effect', 'sparkles')
  await expect.poll(() => layer.locator('.ambient-particle').count()).toBeGreaterThan(10)
  const overlap = await layer.evaluate(el => {
    const particles = [...el.querySelectorAll<HTMLElement>('.ambient-particle')]
    for (const phase of [.24, .48, .76]) {
      for (const particle of particles) {
        const animation = particle.getAnimations()[0]
        if (animation) {
          animation.pause()
          animation.currentTime = Number(animation.effect!.getTiming().duration) * phase
        }
      }
      const boxes = particles.map(node => node.getBoundingClientRect())
      if (boxes.some((a, i) => boxes.slice(i + 1).some(b =>
        a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top))) return true
    }
    return false
  })
  expect(overlap).toBe(false)
  await editor.getByRole('button', { name: 'Назад к эффектам' }).click()
  await editor.getByRole('button', { name: 'Шары', exact: true }).click()
  await expect(layer).toHaveAttribute('data-effect', 'balloons')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByRole('button', { name: 'Конверт', exact: true }).click()
  await openMobilePreview(page)
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
  const burst = preview.locator('.ambient-burst--envelope')
  await expect(burst).toHaveCSS('z-index', '8')
  await expect(burst).toHaveCSS('pointer-events', 'none')
  await expect(burst.locator('span')).toHaveCount(36)
  const visible = await burst.evaluate(el => {
    const particle = el.querySelector('span')!
    const animation = particle.getAnimations()[0]!
    animation.pause()
    animation.currentTime = 500
    const box = particle.getBoundingClientRect()
    const frame = el.getBoundingClientRect()
    const result = Number(getComputedStyle(particle).opacity) > .3 && box.width > 2 && box.right > frame.left && box.left < frame.right && box.bottom > frame.top && box.top < frame.bottom
    animation.play()
    return result
  })
  expect(visible).toBe(true)
  await expect(preview.locator('.ambient-burst--envelope')).toHaveCount(0)
})


test('meeting catalogue offers distinct additional styles', async ({ page }) => {
  await page.goto('/constructor?category=meeting')
  const styles = page.locator('.template-style')
  await expect(styles).toHaveCount(8)
  for (const [label, effect] of [['Романтика','hearts'], ['Под звёздами','stars'], ['Золотой час','sparkles'], ['Лавандовая нежность','snow'], ['Лёгкость','bubbles'], ['Маленький праздник','balloons']]) {
    const style = styles.filter({ hasText: label! })
    await expect(style).toBeVisible()
    await style.click()
    await expect(style).toHaveAttribute('aria-pressed', 'true')
    await expect(page.locator('.ambient-layer--page')).toHaveAttribute('data-effect', effect!)
  }
})
