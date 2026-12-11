import type { PaymentConfig } from '#shared/types/payments'

export default defineEventHandler(async (event) => {
  setResponseHeader(event, 'Cache-Control', 'no-store')
  return await $fetch<PaymentConfig>(useRuntimeConfig(event).backendOrigin + '/api/payments/config', { timeout: 5000 })
})
