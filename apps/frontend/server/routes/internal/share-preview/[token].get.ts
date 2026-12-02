import { isShareKind, type ShareKind } from '#shared/utils/invitation-share'

export default defineEventHandler(async (event): Promise<{ kind: ShareKind }> => {
  setResponseHeader(event, 'Cache-Control', 'private, no-store')
  const token = getRouterParam(event, 'token')
  if (!token || !/^[A-Za-z0-9_-]{43}$/.test(token)) throw createError({ statusCode: 404 })
  try {
    const data = await $fetch<{ kind: unknown }>(useRuntimeConfig(event).backendOrigin + '/api/public/invitations/' + token + '/share-preview', { timeout: 3000, retry: 0 })
    if (!isShareKind(data.kind)) throw new Error('Invalid preview')
    return { kind: data.kind }
  } catch {
    // Do not return a share card for invalid, revoked, expired, or unavailable links.
    throw createError({ statusCode: 404, statusMessage: 'Invitation preview unavailable' })
  }
})
