import type { PublicLegalRevision } from '#shared/types/legal'

export default defineEventHandler(async (event) => {
  setResponseHeader(event, 'Cache-Control', 'no-store')
  const slug = getRouterParam(event, 'slug')
  if (!slug || !['offer', 'privacy', 'cookies', 'consent'].includes(slug)) {
    throw createError({ statusCode: 404, statusMessage: 'Document not found' })
  }
  const { revision } = getQuery(event)
  if (revision !== undefined && (typeof revision !== 'string' || !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(revision))) {
    throw createError({ statusCode: 404, statusMessage: 'Revision not found' })
  }
  const suffix = revision ? '/revisions/' + revision : ''
  return await $fetch<PublicLegalRevision>(useRuntimeConfig(event).backendOrigin + '/api/legal/' + slug + suffix, { timeout: 5000 })
})
