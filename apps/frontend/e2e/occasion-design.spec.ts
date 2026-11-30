import { expect, test } from '@playwright/test'

for (const item of [
  { path: '/date', kind: 'heart', mascot: 'date', id: 'meeting', steps: 3, question: 'Кто выбирает дату и место встречи?' },
  { path: '/birthday', kind: 'gift', mascot: 'birthday', id: 'birthday', steps: 4, question: 'Можно ли отправить открытку ровно в полночь?' },
  { path: '/march-8', kind: 'flower', mascot: 'spring', id: 'spring', steps: 4, question: 'Можно ли поздравить маму, подругу или коллегу?' },
]) {
  test('occasion design and local video: ' + item.id, async ({ page, request }) => {
    for (const width of [390, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      await page.goto(item.path)
      await expect(page.locator('.landing-page')).toHaveAttribute('data-occasion', item.kind)
      await expect(page.locator('.cta-mascot')).toHaveAttribute('data-mascot', item.mascot)
      await expect(page.locator('.landing-step')).toHaveCount(item.steps)
      await expect(page.getByRole('button', { name: item.question })).toBeVisible()
      await expect(page.locator('.landing-action')).toHaveCSS('background-image', 'none')
      const video = page.locator('.occasion-demo video')
      await expect(video).toHaveAttribute('poster', '/demos/' + item.id + '.webp')
      await expect(video.locator('source')).toHaveAttribute('src', '/demos/' + item.id + '.mp4')
      expect(await video.evaluate((node: HTMLVideoElement) => node.paused && !node.autoplay)).toBeTruthy()
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      if (width === 1440) {
        await video.evaluate(async (node: HTMLVideoElement) => { await node.play() })
        await expect.poll(() => video.evaluate((node: HTMLVideoElement) => node.currentTime)).toBeGreaterThan(0)
        await page.locator('.ambient-toggle').first().click()
        await expect.poll(() => video.evaluate((node: HTMLVideoElement) => node.paused)).toBeTruthy()
        await page.locator('.ambient-toggle').first().click()
      }
    }
    const poster = await request.get('/demos/' + item.id + '.webp')
    expect(poster.ok()).toBeTruthy()
    expect(poster.headers()['content-type']).toContain('image/webp')
    const file = await request.get('/demos/' + item.id + '.mp4', { headers: { Range: 'bytes=0-1023' } })
    expect([200, 206]).toContain(file.status())
    expect(file.headers()['content-type']).toContain('video/mp4')
  })
}
