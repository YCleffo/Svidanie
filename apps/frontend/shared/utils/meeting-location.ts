import type { MeetingLocation } from '../types/invitations'

export function mapLinks(place = '', location?: MeetingLocation | null) {
  const query = encodeURIComponent(location ? location.latitude + ',' + location.longitude : place.trim())
  return [
    { name: 'Яндекс Карты', href: location ? 'https://yandex.ru/maps/?pt=' + location.longitude + ',' + location.latitude + '&z=16' : 'https://yandex.ru/maps/' + (query ? '?text=' + query : '') },
    { name: 'Google Maps', href: query ? 'https://www.google.com/maps/search/?api=1&query=' + query : 'https://www.google.com/maps/' },
    { name: 'Apple Maps', href: 'https://maps.apple.com/' + (query ? '?q=' + query : '') },
  ]
}

export function point(latitude: number, longitude: number): MeetingLocation | null {
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude) || Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return null
  return { latitude: Number(latitude.toFixed(6)), longitude: Number(longitude.toFixed(6)), address: '', source: 'manual' }
}

export function addressResults(value: unknown): MeetingLocation[] {
  if (!value || typeof value !== 'object' || !('results' in value) || !Array.isArray(value.results)) return []
  const results: MeetingLocation[] = []
  for (const item of value.results as unknown[]) {
    if (!item || typeof item !== 'object' || !('lat' in item) || !('lon' in item) || !('formatted' in item)) continue
    if (typeof item.lat !== 'number' || typeof item.lon !== 'number' || typeof item.formatted !== 'string') continue
    const position = point(item.lat, item.lon)
    if (position && item.formatted.trim()) results.push({ ...position, address: item.formatted.trim().slice(0, 300), source: 'geoapify' })
    if (results.length === 5) break
  }
  return results
}