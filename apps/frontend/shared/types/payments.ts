export type PaymentMode = 'disabled' | 'mock' | 'yookassa_test' | 'yookassa_live' | 'telegram_stars'
export type PaymentStatus = 'creating' | 'pending' | 'succeeded' | 'canceled' | 'review'
export interface Tariff { label: string, amount_minor: number, enabled: boolean, revision: number }
export type AddonProduct = "edit" | "extend30" | "extend90" | "extend365"
export interface AddonTariff extends Tariff { product: AddonProduct, extension_days: number, edit_credits: number }
export interface PaymentConfig { mode: PaymentMode, tariff: Tariff, available: boolean, addons: AddonTariff[], validity_days: 30, test_refunds_available: boolean }
export interface PaymentOrder { product: "publication" | AddonProduct, extension_days: number, edit_credits: number, credits_used: number, benefits_revoked: boolean, id: string, invitation_id: string, amount_minor: number, label: string, mode: PaymentMode, status: PaymentStatus, confirmation_url: string | null, created_at: string, updated_at: string }
export interface AdminOrder extends Omit<PaymentOrder, 'confirmation_url'> { creator_id: string, provider_id: string | null }
export const paymentLabels: Record<PaymentStatus, string> = { creating: 'Создаётся', pending: 'Ожидает оплаты', succeeded: 'Оплачено', canceled: 'Отменено', review: 'Требует проверки' }
export function rubles(minor: number): string { return new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' }).format(minor / 100) }
export function paymentAmount(amount: number, mode: string): string { return mode === 'telegram_stars' ? amount.toLocaleString('ru-RU') + ' Stars' : rubles(amount) }

export interface StarsTariff { product: PaymentOrder['product'], label: string, amount_xtr: number, enabled: boolean, revision: number }
export interface StarsConfig { currency: 'XTR', available: boolean, refunds_available: boolean, tariffs: StarsTariff[] }
export function starsPaymentConfig(config: StarsConfig): PaymentConfig {
  const publication = config.tariffs.find(row => row.product === 'publication')
  const terms: Record<AddonProduct, [number, number]> = { edit: [0, 1], extend30: [30, 1], extend90: [90, 2], extend365: [365, 4] }
  const tariff = (row: StarsTariff): Tariff => ({ label: row.label, amount_minor: row.amount_xtr, enabled: row.enabled, revision: row.revision })
  return {
    mode: 'telegram_stars', available: config.available && !!publication?.enabled,
    tariff: publication ? tariff(publication) : { label: 'Telegram Stars', amount_minor: 0, enabled: false, revision: 1 },
    addons: config.tariffs.flatMap(row => row.product === 'publication' ? [] : [{ ...tariff(row), enabled: config.available && row.enabled, product: row.product, extension_days: terms[row.product][0], edit_credits: terms[row.product][1] }]),
    validity_days: 30, test_refunds_available: false,
  }
}
