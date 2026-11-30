import { indexEnabled, robotsText, siteOrigin } from '#shared/utils/site-seo'
export default defineEventHandler(event => {
  const config = useRuntimeConfig(event).public
  const origin = siteOrigin(config.siteOrigin)
  setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  setResponseHeader(event, 'Cache-Control', 'no-store')
  return robotsText(origin, indexEnabled(config.indexPublic, origin))
})
