import type { InstallationPublic } from '#shared/types/installation'

export default defineEventHandler(async (event) => {
  setResponseHeader(event, 'Cache-Control', 'no-store')
  return await $fetch<InstallationPublic>(useRuntimeConfig(event).backendOrigin + '/api/installation', { timeout: 5000, retry: 0 })
})
