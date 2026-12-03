// Reproduce silent public demos from actual recipient preview screens.
import { chromium } from 'playwright'
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { execFileSync } from 'node:child_process'
import { fillMeetingTime, finishPreferences, goToPreference } from '../e2e/meeting-time.ts'

const origin = process.env.DEMO_BASE_URL || 'http://127.0.0.1:8077'
if (!['127.0.0.1', 'localhost'].includes(new URL(origin).hostname)) throw new Error('Use a local preview stack')
const dest = resolve(process.env.DEMO_OUTPUT_DIR || 'public/demos')
mkdirSync(dest, { recursive: true })
const tmp = mkdtempSync(join(tmpdir(), 'lovrenta-demos-'))
const browser = await chromium.launch({ channel: process.env.E2E_USE_SYSTEM_CHROME === '1' ? 'chrome' : undefined })
try {
  for (const category of ['meeting', 'birthday', 'spring']) {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 }, reducedMotion: 'reduce', deviceScaleFactor: 1 })
    try {
      await page.clock.setFixedTime(new Date('2030-05-17T09:00:00Z'))
      await page.goto(origin + '/constructor?category=' + category)
      const cookie = page.locator('.cookie-notice button').first()
      if (await cookie.isVisible()) await cookie.click()
      await page.getByRole('button', { name: 'Далее' }).click()
      await page.getByLabel('Имя получателя', { exact: true }).fill('Саша')
      await page.getByRole('button', { name: 'Далее' }).click()
      await page.getByRole('button', { name: 'Посмотреть глазами получателя' }).click()
      const preview = page.locator('.recipient-experience')
      await page.evaluate(() => document.fonts.ready)
      const frames = []
      async function capture(stage) {
        await preview.locator('[data-step="' + stage + '"]').waitFor()
        const path = join(tmp, category + '-' + frames.length + '.png')
        await preview.screenshot({ path, animations: 'disabled' })
        frames.push(path)
      }
      await capture('opening')
      await preview.getByRole('button', { name: 'Открыть' }).click()
      await capture('message')
      await preview.getByRole('button', { name: 'Продолжить' }).click()
      if (category === 'meeting') {
        await capture('decision')
        await preview.getByRole('button', { name: 'Да, с удовольствием' }).click()
        await fillMeetingTime(preview)
        await capture('preferences')
        await goToPreference(preview, 'food')
        await preview.getByRole('button', { name: 'Пицца', exact: true }).click()
        await capture('preferences')
        await goToPreference(preview, 'drinks')
        await preview.getByRole('button', { name: 'Кофе', exact: true }).click()
        await capture('preferences')
        await goToPreference(preview, 'place')
        await preview.getByRole('textbox', { name: 'Место', exact: true }).fill('Любимый парк')
        await capture('preferences')
        await goToPreference(preview, 'activity')
        await capture('preferences')
        await finishPreferences(preview)
        await capture('accepted')
      } else {
        await capture('gift')
        await preview.getByRole('button', { name: 'Открыть сюрприз' }).click()
        await capture('wish')
        await preview.getByRole('button', { name: 'Завершить', exact: true }).click()
        await capture('finished')
      }
      const frameDuration = 2
      const inputs = frames.flatMap(path => ['-loop', '1', '-framerate', '24', '-t', String(frameDuration), '-i', path])
      const filters = frames.map((_, i) => '['+i+':v]scale=360:640:force_original_aspect_ratio=decrease,pad=360:640:(ow-iw)/2:(oh-ih)/2:color=0xfcfafb,setsar=1,format=yuv420p[v'+i+']').join(';') + ';' + frames.map((_, i) => '[v'+i+']').join('') + 'concat=n='+frames.length+':v=1:a=0[out]'
      execFileSync('ffmpeg', ['-y','-hide_banner','-loglevel','error', ...inputs, '-filter_complex', filters, '-map','[out]','-c:v','libx264','-crf','23','-preset','fast','-movflags','+faststart','-an', join(dest,category+'.mp4')], {stdio:'inherit'})
      execFileSync('ffmpeg', ['-y','-hide_banner','-loglevel','error','-i',join(dest,category+'.mp4'),'-frames:v','1','-c:v','libwebp','-quality','82',join(dest,category+'.webp')],{stdio:'inherit'})
      console.log('DEMO_PASS', category, frames.length * frameDuration + 's')
    } finally { await page.close() }
  }
} finally { await browser.close(); rmSync(tmp, { recursive: true, force: true }) }
