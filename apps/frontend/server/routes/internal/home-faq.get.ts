import type { PublicHomeFaq } from '#shared/types/home-faq'

export default defineEventHandler(async (event) => {
  setResponseHeader(event, 'Cache-Control', 'no-store')
  return await $fetch<PublicHomeFaq>(useRuntimeConfig(event).backendOrigin + '/api/home-faq', { timeout: 3000 })
})