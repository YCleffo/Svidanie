import { photonAddress } from '#shared/utils/photon-address'
import { point } from '#shared/utils/meeting-location'

const cache = new Map<string, { address: string, expires: number }>()
let active = false
let lastStart = 0

export default defineEventHandler(async event => {
  setResponseHeader(event, 'Cache-Control', 'private, no-store')
  setResponseHeader(event, 'X-Robots-Tag', 'noindex, nofollow, noarchive')
  if (Number(getRequestHeader(event, 'content-length') ?? 0) > 1024 || getRequestHeader(event, 'sec-fetch-site') === 'cross-site') throw createError({ statusCode: 400, statusMessage: 'Invalid request' })
  const body: unknown = await readBody(event)
  if (!body || typeof body !== 'object' || !('latitude' in body) || !('longitude' in body) || typeof body.latitude !== 'number' || typeof body.longitude !== 'number') throw createError({ statusCode: 400, statusMessage: 'Invalid coordinates' })
  const position = point(body.latitude, body.longitude)
  if (!position) throw createError({ statusCode: 400, statusMessage: 'Invalid coordinates' })
  const config = useRuntimeConfig(event)
  const endpoint = config.photonReverseUrl || (!config.public.siteOrigin ? 'https://photon.komoot.io/reverse' : '')
  if (!endpoint || endpoint === 'disabled') return { address: '' }
  const url = new URL(endpoint)
  if (!['http:', 'https:'].includes(url.protocol)) return { address: '' }
  const lat = position.latitude.toFixed(5), lon = position.longitude.toFixed(5)
  const key = endpoint + '|' + lat + ',' + lon
  const now = Date.now()
  const saved = cache.get(key)
  if (saved && saved.expires > now) return { address: saved.address }
  if (active || now - lastStart < 1100) throw createError({ statusCode: 429, statusMessage: 'Location lookup busy' })
  active = true
  lastStart = now
  try {
    url.searchParams.set('lat', lat)
    url.searchParams.set('lon', lon)
    url.searchParams.set('lang', 'default')
    url.searchParams.set('limit', '1')
    const response = await fetch(url, { headers: { 'User-Agent': 'Lovrenta-location/1.0', Accept: 'application/json' }, signal: AbortSignal.timeout(5500), redirect: 'error' })
    if (!response.ok) throw createError({ statusCode: 503, statusMessage: 'Location lookup unavailable' })
    const value: unknown = await response.json()
    const address = photonAddress(value)
    for (const [k, entry] of cache) if (entry.expires <= now) cache.delete(k)
    if (cache.size >= 256) cache.delete(cache.keys().next().value!)
    cache.set(key, { address, expires: now + 15 * 60 * 1000 })
    return { address }
  } catch {
    throw createError({ statusCode: 503, statusMessage: 'Location lookup unavailable' })
  } finally { active = false }
})