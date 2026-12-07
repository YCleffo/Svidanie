export type PaymentMode = 'disabled' | 'mock' | 'yookassa_test' | 'yookassa_live' | 'telegram_stars'
export const paymentModeLabels: Record<PaymentMode, string> = { disabled: 'Отключена', mock: 'CI — имитация', yookassa_test: 'ЮKassa — тестовый магазин', yookassa_live: 'ЮKassa — рабочий магазин', telegram_stars: 'Telegram Stars' }
export interface MerchantCredentialStatus { mode: "yookassa_test" | "yookassa_live", shop_id: string | null, configured: boolean, source: string, revision: number }
export interface MerchantCredentialConfig { editable: boolean, active_mode: PaymentMode, deployment_target: MerchantCredentialStatus["mode"] | null, telegram_configured: boolean, shops: MerchantCredentialStatus[] }
export type PaymentStatus = 'creating' | 'pending' | 'succeeded' | 'canceled' | 'review'
export interface Tariff { label: string, amount_minor: number, enabled: boolean, revision: number }
export type AddonProduct = "edit" | "extend30" | "extend90" | "extend365"
export interface AddonTariff extends Tariff { product: AddonProduct, extension_days: number, edit_credits: number }
export type PublicationTier = 'standard' | 'premium'
export interface PaymentConfig { mode: PaymentMode, tariff: Tariff, premium?: Tariff | null, premium_available?: boolean, available: boolean, addons: AddonTariff[], validity_days: 30, test_refunds_available: boolean, test_environment?: boolean }
export interface PromoQuote { code: string, original_amount_minor: number, amount_minor: number, currency: 'RUB' | 'XTR' }
export interface Promotion { code: string, percent: number, max_uses: number, scope: 'live' | 'test', enabled: boolean, expires_at: string | null, revision: number, used: number }
export interface PaymentOrder { publication_tier?: PublicationTier, promo_code?: string | null, original_amount_minor?: number | null, product: "publication" | AddonProduct | 'gift_certificate', extension_days: number, edit_credits: number, credits_used: number, benefits_revoked: boolean, id: string, invitation_id: string | null, amount_minor: number, label: string, mode: PaymentMode, status: PaymentStatus, confirmation_url: string | null, created_at: string, updated_at: string }
export interface AdminOrder extends Omit<PaymentOrder, 'confirmation_url'> { creator_id: string, provider_id: string | null }
export const paymentLabels: Record<PaymentStatus, string> = { creating: 'Создаётся', pending: 'Ожидает оплаты', succeeded: 'Оплачено', canceled: 'Отменено', review: 'Требует проверки' }
export function rubles(minor: number): string { return new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' }).format(minor / 100) }
export function paymentAmount(amount: number, mode: string): string { return mode === 'telegram_stars' ? amount.toLocaleString('ru-RU') + ' Stars' : rubles(amount) }

export interface GiftCertificate { order_id: string, order: PaymentOrder, status: 'awaiting_payment' | 'available' | 'redeemed' | 'revoked' | 'cancelled' | 'review', issued: boolean, redeemed_at: string | null }
export interface StarsTariff { product: 'publication' | 'premium' | AddonProduct, label: string, amount_xtr: number, enabled: boolean, revision: number }
export interface StarsConfig { currency: 'XTR', available: boolean, refunds_available: boolean, test_environment?: boolean, tariffs: StarsTariff[] }
export function starsPaymentConfig(config: StarsConfig): PaymentConfig {
  const publication = config.tariffs.find(row => row.product === 'publication')
  const premium = config.tariffs.find(row => row.product === 'premium')
  const terms: Record<AddonProduct, [number, number]> = { edit: [0, 1], extend30: [30, 1], extend90: [90, 2], extend365: [365, 4] }
  const tariff = (row: StarsTariff): Tariff => ({ label: row.label, amount_minor: row.amount_xtr, enabled: row.enabled, revision: row.revision })
  return {
    mode: 'telegram_stars', available: config.available && !!publication?.enabled,
    tariff: publication ? tariff(publication) : { label: 'Telegram Stars', amount_minor: 0, enabled: false, revision: 1 },
    premium: premium ? tariff(premium) : null, premium_available: config.available && !!premium?.enabled,
    addons: config.tariffs.flatMap(row => row.product === 'publication' || row.product === 'premium' ? [] : [{ ...tariff(row), enabled: config.available && row.enabled, product: row.product, extension_days: terms[row.product][0], edit_credits: terms[row.product][1] }]),
    validity_days: 30, test_refunds_available: false, test_environment: config.test_environment ?? false,
  }
}
