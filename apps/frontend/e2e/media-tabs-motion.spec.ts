import { expect, test } from '@playwright/test'

test('media tabs share the sliding capsule and retain file type filters', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 })
  await page.goto('/constructor')
  const select = page.locator('.ambient-editor select')
  if (await select.count()) {
    const icon = await select.evaluate(el => CSS.supports('appearance', 'base-select') ? getComputedStyle(el, '::picker-icon').maskImage : getComputedStyle(el).backgroundImage)
    expect(icon).toContain('svg')
  }
  await page.getByRole('button', { name: 'Далее' }).click()
  const track = page.getByRole('group', { name: 'Тип медиа' })
  const capsule = track.locator('.segmented-capsule')
  const input = page.getByLabel('Медиафайл')
  await track.scrollIntoViewIfNeeded()
  await expect(track.getByRole('radio', { name: 'Фото' })).toBeChecked()
  await expect(input).toHaveAttribute('accept', /image\/jpeg/)
  const start = (await capsule.boundingBox())!
  const frame = (await track.boundingBox())!
  await track.getByRole('radio', { name: 'Аудио' }).check()
  await expect(input).toHaveAttribute('accept', /audio\/mpeg/)
  await track.getByRole('radio', { name: 'Видео' }).check()
  await expect(input).toHaveAttribute('accept', /video\/mp4/)
  await page.mouse.move(0, 0)
  await expect.poll(async () => (await capsule.boundingBox())!.x - start.x).toBeGreaterThan(start.width)
  await expect(capsule).toHaveCSS('transition-duration', '0.32s')
  expect((await track.boundingBox())!.x).toBeCloseTo(frame.x, 1)
  await expect(track).toHaveCSS('translate', 'none')
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(capsule).toHaveCSS('transition-duration', '0s')
})