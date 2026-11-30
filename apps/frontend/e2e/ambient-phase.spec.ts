import { expect, test } from '@playwright/test'

test('independent phases, fade endpoints and pause without resetting the animation', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/')
  const layer = page.locator('.ambient-layer--page')
  const card = page.locator('.invitation-card > .ambient-layer')
  for (const category of ['Свидание', 'День рождения', '8 Марта']) {
    await page.getByRole('button', { name: new RegExp(category) }).click()
    await expect(layer).toHaveAttribute('data-paused', 'false')
    const stats = await layer.evaluate(node => {
      const particles = [...node.querySelectorAll<HTMLElement>('.ambient-particle')]
      const phases = particles.map(particle => {
        const timing = particle.getAnimations()[0]!.effect!.getTiming()
        return -Number(timing.delay) / Number(timing.duration)
      })
      const keyframes = (particles[0]!.getAnimations()[0]!.effect as KeyframeEffect).getKeyframes()
      return { phases, endpoints: [keyframes[0]?.opacity, keyframes.at(-1)?.opacity] }
    })
    expect(new Set(stats.phases.map(value => Math.floor(value * stats.phases.length))).size).toBe(stats.phases.length)
    expect(stats.phases).not.toEqual([...stats.phases].sort((a, b) => a - b))
    expect(stats.endpoints.map(Number)).toEqual([0, 0])
  }
  const particle = layer.locator('.ambient-particle').first()
  const before = await particle.evaluate(node => Number(node.getAnimations()[0]!.currentTime))
  await page.getByRole('button', { name: 'Отключить эффекты' }).click()
  await expect(layer).toHaveCSS('opacity', '0')
  await expect(card).toHaveCSS('opacity', '0')
  await expect(particle).toHaveCSS('animation-play-state', 'paused')
  const frozen = await particle.evaluate(node => Number(node.getAnimations()[0]!.currentTime))
  expect(frozen).toBeGreaterThanOrEqual(before)
  await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))))
  expect(await particle.evaluate(node => Number(node.getAnimations()[0]!.currentTime))).toBe(frozen)
  await page.getByRole('button', { name: 'Включить эффекты' }).click()
  await expect(layer).toHaveCSS('opacity', '1')
  await expect(card).toHaveCSS('opacity', '1')
  await expect.poll(() => particle.evaluate(node => Number(node.getAnimations()[0]!.currentTime))).toBeGreaterThan(frozen)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(layer).toBeHidden()
})
