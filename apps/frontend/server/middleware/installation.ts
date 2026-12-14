import { setupAdminPages, setupDestination, type InstallationPublic } from '#shared/types/installation'
import { robotsText } from '#shared/utils/site-seo'

export default defineEventHandler(async (event) => {
  const path = getRequestURL(event).pathname.replace(/\/+$/, '') || '/'
  // These endpoints serve only infrastructure status, branding or the installation shell.
  if (['/healthz', '/internal/installation', '/internal/branding', '/admin/login', ...setupAdminPages].includes(path)
    || /^\/(?:_nuxt|brand)(?:\/|$)/.test(path)) return
  const config = useRuntimeConfig(event)
  let state: InstallationPublic
  try {
    state = await $fetch<InstallationPublic>(config.backendOrigin + '/api/installation', { retry: 0, timeout: 5000 })
  } catch {
    setResponseHeader(event, 'Cache-Control', 'no-store')
    throw createError({ statusCode: 503, statusMessage: 'Installation state unavailable' })
  }
  if (!state.required) {
    if (state.preview) setResponseHeader(event, 'Cache-Control', 'no-store')
    if (path === '/setup' && ['GET', 'HEAD'].includes(getMethod(event))) return sendRedirect(event, '/admin/setup', 302)
    return
  }
  if (path === '/setup') {
    setResponseHeader(event, 'X-Robots-Tag', 'noindex, nofollow, noarchive')
    return
  }
  setResponseHeader(event, 'Cache-Control', 'no-store')
  setResponseHeader(event, 'X-Robots-Tag', 'noindex, nofollow, noarchive')
  if (path === '/robots.txt') {
    setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
    return robotsText(null, false)
  }
  if (path === '/sitemap.xml' || path.startsWith('/internal/') || !['GET', 'HEAD'].includes(getMethod(event))) {
    throw createError({ statusCode: 503, statusMessage: 'Installation required' })
  }
  const destination = setupDestination(path)
  if (destination) return sendRedirect(event, destination, 302)
})
