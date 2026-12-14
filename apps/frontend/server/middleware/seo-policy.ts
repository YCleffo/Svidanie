import { indexEnabled, legacyRoutes, privatePath, siteOrigin } from '#shared/utils/site-seo'
export default defineEventHandler(event => {
  const path = getRequestURL(event).pathname
  const config = useRuntimeConfig(event).public
  const origin = siteOrigin(config.siteOrigin)
  if (['GET', 'HEAD'].includes(getMethod(event)) && Object.prototype.hasOwnProperty.call(legacyRoutes, path)) {
    return sendRedirect(event, legacyRoutes[path]!, 308)
  }
  const discovery = path === '/robots.txt' || path === '/sitemap.xml'
  if (!indexEnabled(config.indexPublic, origin) || (!discovery && privatePath(path))) {
    setResponseHeader(event, 'X-Robots-Tag', 'noindex, nofollow, noarchive')
  }
})
