import { openRecipientOpening, openScenarioPreview } from './constructor-preview'
import { openMobilePreview, closeMobilePreview } from './helpers/mobile-preview'
import { expect, test, type Page } from '@playwright/test'
import { defaultBackground } from '../shared/types/background'
import { emptyCustomization } from '../shared/utils/recipient-flow'

const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII=', 'base64')
function wave() {
  const bytes = 16000 * 2 * 12
  const buffer = Buffer.alloc(44 + bytes)
  buffer.write('RIFF')
  buffer.writeUInt32LE(36 + bytes, 4)
  buffer.write('WAVEfmt ', 8)
  buffer.writeUInt32LE(16, 16)
  buffer.writeUInt16LE(1, 20)
  buffer.writeUInt16LE(1, 22)
  buffer.writeUInt32LE(16000, 24)
  buffer.writeUInt32LE(32000, 28)
  buffer.writeUInt16LE(2, 32)
  buffer.writeUInt16LE(16, 34)
  buffer.write('data', 36)
  buffer.writeUInt32LE(bytes, 40)
  return buffer
}

async function openSavedMedia(page: Page, kind: 'audio' | 'video') {
  const token = 'w'.repeat(43)
  const api = '/api/public/invitations/' + token
  const id = 'c38ea60d-56c1-43b1-b65a-509aa9c60f53'
  const config = emptyCustomization()
  if (kind === 'video') config.media_layout = { [id]: 'background' }
  await page.route('**' + api + '/access', route => route.fulfill({ json: { state: 'ready' } }))
  await page.route('**' + api + '/open', route => route.fulfill({ status: 204 }))
  await page.route('**' + api, route => route.fulfill({ json: {
    title: 'Послание', default_message: 'Тест', animation: 'none', icon: 'heart', responded: false,
    content: { mode: 'invitation', theme: 'rose', recipient: '', message: '', background: defaultBackground(), scenario: config },
    attachments: [{ id, kind }],
  } }))
  await page.route('**' + api + '/media/' + id, async route => {
    if (kind === 'video') return route.fulfill({ status: 302, headers: { location: '/demos/meeting.mp4' } })
    const body = wave()
    const range = /^bytes=(\d+)-(\d*)$/.exec(route.request().headers().range ?? '')
    if (!range) return route.fulfill({ contentType: 'audio/wav', headers: { 'accept-ranges': 'bytes' }, body })
    const start = Number(range[1]), end = range[2] ? Math.min(Number(range[2]), body.length - 1) : body.length - 1
    return route.fulfill({ status: 206, contentType: 'audio/wav', headers: { 'accept-ranges': 'bytes', 'content-range': `bytes ${start}-${end}/${body.length}` }, body: body.subarray(start, end + 1) })
  })
  await page.goto('/invite/' + token)
}

test('photo placement is shared with the card and separate scenario step', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/constructor?category=meeting')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  const stage = page.locator('.recipient-stage')
  await openMobilePreview(page)
  await openScenarioPreview(page)
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  await page.getByLabel('Медиафайл').setInputFiles({ name: 'photo.png', mimeType: 'image/png', buffer: png })
  const settings = page.getByRole('group', { name: 'Расположение: photo.png' })
  await expect(settings.getByRole('radio', { name: 'Фон', exact: true })).toBeChecked()
  await openRecipientOpening(preview)
  await expect(stage.locator('.card-media-background img')).toBeVisible()
  await settings.getByRole('radio', { name: 'Выше', exact: true }).check()
  await expect(stage.locator('[data-media-placement="above"] img')).toBeVisible()
  await expect(stage.locator('.card-media-background')).toHaveCount(0)
  await settings.getByRole('radio', { name: 'Ниже', exact: true }).check()
  await expect(stage.locator('[data-media-placement="below"] img')).toBeVisible()
  await settings.getByRole('radio', { name: 'Отдельно', exact: true }).check()
  await expect(stage.locator('.local-media-preview')).toHaveCount(0)
  await expect(preview.getByText('Этап 2 из 3')).toBeVisible()
  await preview.getByRole('button', { name: 'Продолжить', exact: true }).click()
  await expect(stage).toHaveAttribute('data-step', 'media')
  await expect(preview.getByText('Этап 2 из 3')).toBeVisible()
  await expect(stage.locator('[data-media-placement="step"] img')).toBeVisible()
  await preview.getByRole('button', { name: 'Продолжить', exact: true }).click()
  await expect(stage).toHaveAttribute('data-step', 'decision')
})

test('saved music without a placement keeps playing across the scenario', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 })
  await openSavedMedia(page, 'audio')
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
  const player = preview.locator('.recipient-music .lovrenta-player')
  const audio = player.locator('audio')
  await expect(player.getByRole('slider')).toHaveCount(1)
  await expect(player.getByRole('slider', { name: 'Перемотка' })).toBeEnabled()
  await player.getByRole('button', { name: 'Воспроизвести' }).click()
  await expect(audio).toHaveJSProperty('paused', false)
  await player.getByRole('button', { name: 'Выключить звук' }).click()
  await expect(audio).toHaveJSProperty('muted', true)
  await preview.getByRole('button', { name: 'Продолжить', exact: true }).click()
  await expect(audio).toHaveJSProperty('paused', false)
  await expect(audio).toHaveJSProperty('muted', true)
  await player.getByRole('button', { name: 'Включить звук' }).click()
  await expect(audio).toHaveJSProperty('muted', false)
  // CSS transitions can report intermediate colors in oklab on Chromium.
  // Compare the real resting colors after the pointer leaves the controls.
  await page.mouse.move(0, 0)
  await expect.poll(() => player.evaluate(el => {
    const icon = getComputedStyle(el.querySelector('.player-mute')!).color
    const accent = getComputedStyle(el.querySelector('.player-play .player-face')!).backgroundColor
    return icon === accent
  })).toBe(true)
  await player.getByRole('button', { name: 'Пауза' }).click()
})

test('saved background video still plays muted and respects motion settings', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 })
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await openSavedMedia(page, 'video')
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
  const video = preview.locator('.card-media-background video')
  await expect(video).toHaveJSProperty('muted', true)
  await expect(video).toHaveJSProperty('loop', true)
  await expect(video).toHaveJSProperty('controls', false)
  await expect(video).toHaveJSProperty('paused', false)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(video).toHaveJSProperty('paused', true)
})

for (const kind of ['audio', 'video'] as const) {
  test(`new ${kind} can be placed above, below or on a separate screen, without background`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 900 })
    await page.goto('/constructor?category=meeting')
    await page.getByRole('button', { name: 'Далее', exact: true }).click()
    await page.getByRole('group', { name: 'Тип медиа' }).getByRole('radio', { name: kind === 'audio' ? 'Аудио' : 'Видео' }).check()
    const name = kind === 'audio' ? 'music.wav' : 'video.mp4'
    const buffer = kind === 'audio' ? wave() : await (await page.request.get('/demos/meeting.mp4')).body()
    await page.getByLabel('Медиафайл').setInputFiles({ name, mimeType: kind === 'audio' ? 'audio/wav' : 'video/mp4', buffer })
    const layout = page.getByRole('group', { name: 'Расположение: ' + name })
    await expect(layout.getByRole('radio', { name: 'Фон', exact: true })).toHaveCount(0)
    await expect(layout.getByRole('radio', { name: 'Ниже' })).toBeChecked()
    await openMobilePreview(page)
    await openScenarioPreview(page)
    const scenario = page.getByRole('region', { name: 'Сценарий получателя' })
    await openRecipientOpening(scenario)
    await expect(scenario.locator('[data-media-placement=below][data-kind="' + kind + '"]')).toBeVisible()
    await closeMobilePreview(page)
    await layout.getByRole('radio', { name: 'Выше' }).check()
    await openMobilePreview(page)
    await openScenarioPreview(page)
    await expect(scenario.locator('[data-media-placement=above][data-kind="' + kind + '"]')).toBeVisible()
    await closeMobilePreview(page)
    await layout.getByRole('radio', { name: 'Отдельно' }).check()
    await openMobilePreview(page)
    await openScenarioPreview(page)
    await expect(scenario.locator('.recipient-stage ' + kind)).toHaveCount(0)
    await scenario.getByRole('button', { name: 'Продолжить', exact: true }).click()
    await expect(scenario.locator('.recipient-stage')).toHaveAttribute('data-step', 'media')
    await expect(scenario.locator('[data-media-placement=step][data-kind="' + kind + '"]')).toBeVisible()
  })
}

test('player timeline uses a slim themed rail and animated stationary controls', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.goto('/constructor?category=meeting')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByRole('group', { name: 'Тип медиа' }).getByRole('radio', { name: 'Аудио' }).check()
  await page.getByLabel('Медиафайл').setInputFiles({ name: 'music.wav', mimeType: 'audio/wav', buffer: wave() })
  await openMobilePreview(page)
  await openScenarioPreview(page)
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  await openRecipientOpening(preview)
  const player = preview.locator('.lovrenta-player[data-media-placement=below][data-kind=audio]')
  const seek = player.getByRole('slider', { name: 'Перемотка' })
  const rail = player.locator('.player-rail')
  const thumb = player.locator('.player-thumb')
  const audio = player.locator('audio')
  await expect(seek).toBeEnabled()
  await page.mouse.move(0, 0)
  await expect.poll(() => rail.evaluate(el => parseFloat(getComputedStyle(el).height))).toBeCloseTo(4, 1)
  await expect(thumb).toHaveCSS('opacity', '0')
  await seek.hover()
  await expect.poll(() => rail.evaluate(el => parseFloat(getComputedStyle(el).height))).toBeCloseTo(6, 1)
  await expect(thumb).toHaveCSS('opacity', '1')
  const bounds = (await seek.boundingBox())!
  await seek.click({ position: { x: bounds.width / 2, y: bounds.height / 2 } })
  await expect.poll(() => audio.evaluate((el: HTMLMediaElement) => el.currentTime)).toBeCloseTo(6, 0)
  await seek.press('End')
  await expect.poll(() => audio.evaluate((el: HTMLMediaElement) => el.currentTime)).toBeCloseTo(12, 0)
  await seek.press('Home')
  await expect.poll(() => audio.evaluate((el: HTMLMediaElement) => el.currentTime)).toBe(0)
  const play = player.getByRole('button', { name: 'Воспроизвести' })
  const face = play.locator('.player-face')
  const before = (await play.boundingBox())!
  await play.hover({ position: { x: before.width - 4, y: before.height / 2 } })
  await expect.poll(() => face.evaluate(el => parseFloat(getComputedStyle(el).translate) || 0)).toBeGreaterThan(.2)
  expect((await play.boundingBox())!.x).toBeCloseTo(before.x, 1)
  await play.click()
  await expect(audio).toHaveJSProperty('paused', false)
  await expect.poll(() => audio.evaluate((el: HTMLMediaElement) => el.currentTime)).toBeGreaterThan(.1)
  await player.getByRole('button', { name: 'Пауза' }).click()
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(thumb).toHaveCSS('transition-duration', '0s')
  await expect(face).toHaveCSS('transition-duration', '0s')
})
