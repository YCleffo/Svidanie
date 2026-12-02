import type { LegalRevision } from '#shared/types/legal'

export default defineEventHandler(async (event) => {
  setResponseHeader(event, 'Cache-Control', 'no-store')
  const slug = getRouterParam(event, 'slug')
  if (!slug || !['offer', 'privacy', 'cookies', 'consent'].includes(slug)) {
    throw createError({ statusCode: 404, statusMessage: 'Document not found' })
  }
  return await $fetch<LegalRevision>(useRuntimeConfig(event).backendOrigin + '/api/legal/' + slug, { timeout: 5000 })
})
