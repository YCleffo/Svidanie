import type { PublicBranding } from '#shared/types/branding'

export default defineEventHandler(async (event) => {
  setResponseHeader(event, 'Cache-Control', 'no-store')
  const config = useRuntimeConfig(event)
  return await $fetch<PublicBranding>(config.backendOrigin + '/api/branding', { timeout: 3000 })
})
