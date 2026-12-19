import { openRecipientOpening, openScenarioPreview, finishConstructorReview } from './constructor-preview'
import { openMobilePreview } from './helpers/mobile-preview'
import { randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { loginMiniApp } from './helpers/auth'
import type { Invitation } from '../shared/types/invitations'

function silentWave(): Buffer {
  const sampleRate = 16000
  const pcmBytes = 4 * sampleRate * 2
  const wave = Buffer.alloc(44 + pcmBytes)
  wave.write('RIFF')
  wave.writeUInt32LE(36 + pcmBytes, 4)
  wave.write('WAVEfmt ', 8)
  wave.writeUInt32LE(16, 16)
  wave.writeUInt16LE(1, 20)
  wave.writeUInt16LE(1, 22)
  wave.writeUInt32LE(sampleRate, 24)
  wave.writeUInt32LE(sampleRate * 2, 28)
  wave.writeUInt16LE(2, 32)
  wave.writeUInt16LE(16, 34)
  wave.write('data', 36)
  wave.writeUInt32LE(pcmBytes, 40)
  return wave
}

test('a published birthday gift keeps media on the chosen pages and receives a wish', async ({ page, browser, baseURL }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  test.skip(process.env.PAYMENT_MODE !== 'mock' || process.env.IDENTITY_TEST_PROJECT !== 'svidanie-ci' || token !== 'synthetic-test-token', 'Requires an isolated payment and Telegram fixture')
  if (!token || !baseURL) throw new Error('Missing isolated settings')
  test.setTimeout(60_000)
  const headers = { Origin: baseURL }
  await loginMiniApp(page.request, headers, token, { id: randomInt(2_000_000_000, 3_000_000_000), first_name: 'Автор сюрприза' })
  await page.goto('/constructor?category=birthday')
  await page.getByRole('button', { name: 'Далее' }).click()
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.getByLabel('Послание', { exact: true }).fill('С днём рождения, Саша!')
  await page.getByLabel('Что ждёт получателя').fill('Билеты на концерт')
  await page.getByLabel('Когда ждать подарок').fill('Сегодня в 19:00')
  await expect(page.getByText('Файлы для открытки: 0/5')).toBeVisible()
  const picker = page.getByRole('group', { name: 'Тип медиа' })
  const upload = page.getByLabel('Медиафайл')
  await picker.getByRole('radio', { name: 'Аудио' }).check()
  await upload.setInputFiles({ name: 'greeting.wav', mimeType: 'audio/wav', buffer: silentWave() })
  const demo = await page.request.get('/demos/birthday.mp4')
  expect(demo.ok()).toBeTruthy()
  await picker.getByRole('radio', { name: 'Видео' }).check()
  await upload.setInputFiles({ name: 'greeting.mp4', mimeType: 'video/mp4', buffer: await demo.body() })
  await picker.getByRole('radio', { name: 'Фото' }).check()
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII=', 'base64')
  await upload.setInputFiles({ name: 'page.png', mimeType: 'image/png', buffer: png })
  await page.getByRole('button', { name: 'Добавить страницу' }).click()
  await page.getByLabel('Фото страницы 2').selectOption({ label: 'page.png' })
  await expect(page.getByText('Файлы для открытки: 3/5')).toBeVisible()

  await page.getByRole('button', { name: 'Далее' }).click()
  await finishConstructorReview(page)
  await page.getByRole('button', { name: 'Сохранить открытку' }).click()
  await expect(page.getByText('Открытка сохранена.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Перейти к оплате', exact: true }).click()
  await page.getByRole('button', { name: 'Подтвердить тестовую оплату' }).click()
  const publishedLink = page.getByLabel('Ссылка на открытку')
  await expect(publishedLink).toHaveValue(/\/invite\/[A-Za-z0-9_-]{43}$/)
  const url = await publishedLink.inputValue()
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write'])
  await page.getByRole('button', { name: 'Копировать ссылку', exact: true }).click()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(url)
  await page.getByRole('link', { name: 'Мои открытки' }).click()
  await expect(page).toHaveURL(/\/account$/)

  const guest = await browser.newContext({ baseURL })
  try {
    const receiver = await guest.newPage()
    await receiver.goto(url)
    const card = receiver.getByRole('region', { name: 'Сценарий получателя' })
    await expect(card.locator('.recipient-progress')).toBeHidden()
    await expect(card.locator('.scratch-surface')).toBeVisible()
    await openRecipientOpening(card)
    await expect(card.getByText('С днём рождения, Саша!')).toBeVisible()
    await expect(card.getByText('Этап 2 из 3')).toBeVisible()
    await expect(card.locator('.recipient-stage img')).toHaveCount(0)

    for (const kind of ['audio', 'video']) {
      const player = card.locator('.lovrenta-player[data-kind="' + kind + '"]')
      const media = player.locator(kind)
      await expect(media).toHaveJSProperty('controls', false)
      const timeline = player.getByRole('slider', { name: 'Перемотка' })
      await expect(timeline).toBeEnabled()
      await player.getByRole('button', { name: 'Воспроизвести' }).click()
      await expect(media).toHaveJSProperty('paused', false)
      await player.getByRole('button', { name: 'Пауза' }).click()
      await expect(media).toHaveJSProperty('paused', true)
      await player.getByRole('button', { name: 'Выключить звук' }).click()
      await expect(media).toHaveJSProperty('muted', true)
      await expect(player.getByRole('slider', { name: 'Громкость' })).toHaveCount(0)
      await player.getByRole('button', { name: 'Включить звук' }).click()
      await expect(media).toHaveJSProperty('muted', false)
      await timeline.press('Home')
      await timeline.press('ArrowRight')
      await expect.poll(() => media.evaluate((element: HTMLMediaElement) => element.currentTime)).toBeGreaterThan(0)
      if (kind === 'video') {
        const fullscreen = player.getByRole('button', { name: 'Полноэкранный режим' })
        await fullscreen.click()
        await expect.poll(() => receiver.evaluate(() => document.fullscreenElement?.getAttribute('data-kind'))).toBe('video')
        await fullscreen.click()
        await expect.poll(() => receiver.evaluate(() => document.fullscreenElement === null)).toBe(true)
      }
    }

    await card.getByRole('button', { name: 'Продолжить' }).click()
    await expect(card.getByText('Этап 2 из 3')).toBeVisible()
    await expect(card.locator('[data-page-photo] img')).toBeVisible()
    await card.getByRole('button', { name: 'Продолжить' }).click()
    await expect(card.getByText('Когда ждать подарок: Сегодня в 19:00')).toBeVisible()
    await card.getByRole('button', { name: 'Открыть сюрприз' }).click()
    await expect(card.getByText('Этап 2 из 3')).toBeVisible()
    await expect(card.getByText('Билеты на концерт')).toBeVisible()
    await card.getByRole('button', { name: 'Впечатление', exact: true }).click()
    await card.getByLabel('Ответ автору').fill('Спасибо за сюрприз!')
    await card.getByRole('button', { name: 'Отправить ответ' }).click()
    await expect(card.getByText('Этап 3 из 3')).toBeVisible()
    await expect(receiver.getByText('Ответ сохранён.')).toBeVisible()
  } finally {
    await guest.close()
  }

  await page.reload()
  await expect(page.getByText('Ответ: Получено пожелание')).toBeVisible()
  await expect(page.getByText('Спасибо за сюрприз!', { exact: true })).toBeVisible()
  const cards = await (await page.request.get('/api/invitations')).json() as Invitation[]
  expect(cards[0]?.content.scenario?.opening?.mode).toBe('scratch')
  expect(cards[0]?.response?.gift).toEqual({ choice: 'Впечатление', note: 'Спасибо за сюрприз!' })
  expect(cards[0]?.content.scenario?.pages?.[0]?.photo_id).toBe(cards[0]?.attachments.find(item => item.kind === 'image')?.id)
})

test('a New Year preview keeps the seasonal choice within the common viewing phase', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/constructor?category=new-year')
  await openMobilePreview(page)
  await openScenarioPreview(page)
  const card = page.getByRole('region', { name: 'Сценарий получателя' })
  await expect(card.locator('.recipient-progress')).toBeHidden()
  await openRecipientOpening(card)
  await card.getByRole('button', { name: 'Продолжить' }).click()
  await expect(card.getByRole('heading', { name: 'Сюрприз под ёлкой' })).toBeVisible()
  await expect(card.getByText('Этап 2 из 3')).toBeVisible()
  await card.getByRole('button', { name: 'Открыть сюрприз' }).click()
  await card.getByRole('button', { name: 'Вечер с какао' }).click()
  await card.getByRole('button', { name: 'Отправить ответ' }).click()
  await expect(card.getByText('Этап 3 из 3')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})
