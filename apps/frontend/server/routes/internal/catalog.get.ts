import type { PublicCatalog } from '#shared/types/catalog'

export default defineEventHandler(async (event) => {
  setResponseHeader(event, 'Cache-Control', 'no-store')
  return await $fetch<PublicCatalog>(useRuntimeConfig(event).backendOrigin + '/api/catalog', { timeout: 3000 })
})
