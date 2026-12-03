export default defineEventHandler(event => {
  if (!['GET', 'HEAD'].includes(getMethod(event))) return
  const path = getRequestURL(event).pathname
  // All current HTML routes are extensionless. Keep hashed static assets
  // cacheable and do not change API, internal routes or static media.
  if (/^\/(?:_nuxt|api|internal)(?:\/|$)/.test(path) || /\.[^/]+$/.test(path)) return
  setResponseHeader(event, 'Cache-Control', 'no-store')
})
