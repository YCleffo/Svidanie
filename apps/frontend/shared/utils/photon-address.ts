export function photonAddress(value: unknown): string {
  if (!value || typeof value !== 'object' || !('features' in value) || !Array.isArray(value.features)) return ''
  const feature: unknown = value.features[0]
  if (!feature || typeof feature !== 'object' || !('properties' in feature) || !feature.properties || typeof feature.properties !== 'object') return ''
  const props = feature.properties as Record<string, unknown>
  const field = (key: string) => typeof props[key] === 'string' ? props[key].trim() : ''
  const street = [field('street'), field('housenumber')].filter(Boolean).join(', ')
  const parts = [field('city') || field('town') || field('village') || field('locality'), street || field('name'), field('district'), field('state'), field('country')].filter(Boolean)
  return [...new Set(parts)].join(', ').slice(0, 300)
}