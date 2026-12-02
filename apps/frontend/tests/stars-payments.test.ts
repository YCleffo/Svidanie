import { describe, expect, it } from 'vitest'
import { paymentAmount, starsPaymentConfig } from '../shared/types/payments'

describe('Stars prices', () => {
  it('does not convert integer XTR to rubles', () => {
    expect(paymentAmount(120, 'telegram_stars')).toBe('120 Stars')
    expect(paymentAmount(120, 'yookassa_live')).not.toBe('120 Stars')
  })
  it('keeps all checkout options disabled while server gate is off', () => {
    const config = starsPaymentConfig({
      currency: 'XTR', available: false, refunds_available: false,
      tariffs: [
        { product: 'publication', label: 'Publication', amount_xtr: 120, revision: 1, enabled: true },
        { product: 'extend30', label: 'Extension', amount_xtr: 45, revision: 1, enabled: true },
      ],
    })
    expect(config.mode).toBe('telegram_stars')
    expect(config.tariff.amount_minor).toBe(120)
    expect(config.available).toBe(false)
    expect(config.addons[0]?.enabled).toBe(false)
  })
})