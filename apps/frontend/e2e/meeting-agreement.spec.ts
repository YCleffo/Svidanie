import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { defaultBackground } from '../shared/types/background'
import { emptyCustomization, defaultOpening } from '../shared/utils/recipient-flow'
import type { MeetingAgreement, PublicInvitation } from '../shared/types/invitations'

const token = 'B'.repeat(43)
const api = '**/api/public/invitations/' + token

test('recipient sees the latest proposal and confirms a specific version', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const initial: MeetingAgreement = {
    version: 2, status: 'pending', proposer: 'author', fields: ['date', 'time', 'place'],
    details: { date: '2027-01-10', time: '18:30', place: 'Cafe', location: null },
    updated_at: new Date().toISOString(),
  }
  let state = initial
  let posts = 0
  const invitation: PublicInvitation = {
    category_id: 'meeting', title: 'Встреча', default_message: 'Привет', icon: 'heart', animation: 'none',
    content: { recipient: 'Саша', message: 'Встреча', mode: 'invitation', theme: 'rose', background: defaultBackground(),
      scenario: { ...emptyCustomization(), meeting: { negotiate: true, owners: {}, values: {} }, opening: defaultOpening('none') } },
    attachments: [], responded: true, expires_at: new Date(Date.now() + 86400000).toISOString(),
    meeting_agreement: initial,
  }
  await page.route(api + '/access', route => route.fulfill({ json: { state: 'ready', opens_at: null } }))
  await page.route(api, route => route.fulfill({ json: invitation }))
  await page.route(api + '/meeting', async route => {
    if (route.request().method() === 'GET') return route.fulfill({ json: state })
    posts++
    const body = route.request().postDataJSON()
    if (posts === 1) {
      expect(body).toEqual({ version: 2, action: 'confirm' })
      state = { ...state, version: 3, details: { ...state.details, place: 'Park' } }
      return route.fulfill({ status: 409, json: { detail: 'Stale meeting version' } })
    }
    expect(body).toEqual({ version: 3, action: 'confirm' })
    state = { ...state, version: 4, status: 'confirmed' }
    return route.fulfill({ json: state })
  })
  await page.goto('/invite/' + token)
  const panel = page.getByRole('region', { name: 'Согласование встречи' })
  await expect(panel.getByText('Cafe', { exact: true })).toBeVisible()
  await panel.getByRole('button', { name: 'Подтвердить детали' }).click()
  await expect(panel.getByText(/Детали уже изменились/)).toBeVisible()
  await panel.getByRole('button', { name: 'Обновить согласование' }).click()
  await expect(panel.getByText('Park', { exact: true })).toBeVisible()
  await panel.getByRole('button', { name: 'Подтвердить детали' }).click()
  await expect(panel.getByText('Встреча согласована', { exact: true })).toBeVisible()
  await expect(panel.getByRole('button', { name: 'Предложить изменения' })).toHaveCount(0)
  expect(posts).toBe(2)
  await panel.getByRole('button', { name: 'Календарь и напоминания' }).click()
  const dialog = page.getByRole('dialog', { name: 'Календарь и напоминания' })
  await dialog.getByLabel('Часовой пояс').selectOption('180')
  await dialog.getByRole('group', { name: 'Напомнить заранее' }).getByRole('radio', { name: '15 мин', exact: true }).check()
  await dialog.getByRole('group', { name: 'Календарь', exact: true }).getByRole('radio', { name: 'Apple / iOS' }).check()
  const downloadPromise = page.waitForEvent('download')
  await dialog.getByRole('button', { name: 'Добавить в Apple Calendar (ICS)' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('lovrenta-meeting.ics')
  const ics = await readFile(await download.path(), 'utf8')
  expect(ics).toContain('DTSTART:20270110T153000Z')
  expect(ics).toContain('DTEND:20270110T163000Z')
  expect(ics).toContain('TRIGGER:-PT15M')
  expect(ics).toContain('LOCATION:Park')
  await dialog.getByRole('group', { name: 'Календарь', exact: true }).getByRole('radio', { name: 'Другой' }).check()
  await expect(dialog.getByRole('button', { name: 'Скачать ICS для другого календаря' })).toBeVisible()
  await dialog.getByRole('group', { name: 'Календарь', exact: true }).getByRole('radio', { name: 'Google' }).check()
  const google = await dialog.getByRole('link', { name: 'Добавить в Google Calendar' }).getAttribute('href')
  expect(new URL(google!).searchParams.get('dates')).toBe('20270110T153000Z/20270110T163000Z')
})

test('constructor restores the opt-in agreement setting', async ({ page }) => {
  await page.route('**/api/identity/me', route => route.fulfill({ status: 401, json: {} }))
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  const toggle = page.getByRole('switch', { name: 'Согласовать встречу вместе' })
  await expect(toggle).toBeVisible()
  await toggle.check()
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('loventra:constructor-draft:v1'))).toContain('"negotiate":true')
  await page.reload()
  await expect(toggle).toBeChecked()
})
