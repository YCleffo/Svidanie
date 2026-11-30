import { indexEnabled, sitemapXml, siteOrigin } from '#shared/utils/site-seo'
export default defineEventHandler(event => {
  const config = useRuntimeConfig(event).public
  const origin = siteOrigin(config.siteOrigin)
  setResponseHeader(event, 'Content-Type', 'application/xml; charset=utf-8')
  setResponseHeader(event, 'Cache-Control', 'no-store')
  return sitemapXml(origin, indexEnabled(config.indexPublic, origin))
})
