import { describe, expect, it } from 'vitest'
import { telegramLaunchPath } from '../shared/utils/telegram-launch'

describe('Telegram launch routing', () => {
  it('resolves only supported sections', () => {
    expect(telegramLaunchPath('create')).toBe('/constructor')
    expect(telegramLaunchPath('cards')).toBe('/account')
    expect(telegramLaunchPath('referral')).toBe('/partners')
    expect(telegramLaunchPath('support')).toBe('/support')
    expect(telegramLaunchPath('paysupport')).toBe('/support')
  })
  it('preserves valid invitation and referral codes', () => {
    const token = 'a'.repeat(43)
    expect(telegramLaunchPath('card_' + token)).toBe('/invite/' + token)
    expect(telegramLaunchPath('ref_' + 'b'.repeat(24))).toBe('/account?ref=' + 'b'.repeat(24))
  })
  it('rejects external routes, traversal and malformed codes', () => {
    for (const input of ['https://evil.example', '//evil.example', 'card_../admin', 'ref_bad', 'card_' + 'a'.repeat(42), 'order_123']) {
      expect(telegramLaunchPath(input)).toBeNull()
    }
  })
})
