export type PaymentMode = 'disabled' | 'mock' | 'yookassa_test' | 'yookassa_live'
export type PaymentStatus = 'creating' | 'pending' | 'succeeded' | 'canceled' | 'review'
export interface Tariff { label: string, amount_minor: number, enabled: boolean, revision: number }
export interface PaymentConfig { mode: PaymentMode, tariff: Tariff, available: boolean, validity_days: 30 }
export interface PaymentOrder { id: string, invitation_id: string, amount_minor: number, label: string, mode: PaymentMode, status: PaymentStatus, confirmation_url: string | null, created_at: string, updated_at: string }
export interface AdminOrder extends Omit<PaymentOrder, 'confirmation_url'> { creator_id: string, provider_id: string | null }
export const paymentLabels: Record<PaymentStatus, string> = { creating: 'Создаётся', pending: 'Ожидает оплаты', succeeded: 'Оплачено', canceled: 'Отменено', review: 'Требует проверки' }
export function rubles(minor: number): string { return new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' }).format(minor / 100) }
