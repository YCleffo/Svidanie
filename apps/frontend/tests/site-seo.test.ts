import { describe, expect, it } from 'vitest'
import { siteOrigin, indexEnabled, publicPage, privatePath, sitemapXml, robotsText, legacyRoutes, structuredPage } from '../shared/utils/site-seo'

describe('SEO policy', () => {
  it('only emits public structured data with an enabled trusted origin', () => {
    const data = structuredPage('/new-year/', 'https://example.com', true, 'Lovrenta', 'New year', '</script><script>bad</script>')
    expect(data).not.toContain('<')
    const parsed = JSON.parse(data!)
    expect(parsed['@graph'][1].url).toBe('https://example.com/new-year')
    expect(parsed['@graph'][1].description).toBe('</script><script>bad</script>')
    for (const path of ['/invite/secret', '/account', '/admin', '/constructor', '/missing']) expect(structuredPage(path, 'https://example.com', true, 'Name', 'Title', 'Description')).toBeNull()
    expect(structuredPage('/', 'https://example.com', false, 'Name', 'Title', 'Description')).toBeNull()
    expect(structuredPage('/', null, true, 'Name', 'Title', 'Description')).toBeNull()
  })
  it('fails closed on missing or unsafe origins', () => {
    for (const raw of ['', null, 'http://example.com', 'https://localhost', 'https://127.0.0.1', 'https://example.com:8443', 'https://user:pass@example.com', 'https://example.com/path', 'https://example.com?token=a', 'https://example.com/#token', '//evil.example', 'https://example.com\n']) {
      expect(siteOrigin(raw)).toBeNull()
    }
    expect(siteOrigin('https://example.com/')).toBe('https://example.com')
    expect(indexEnabled('true', null)).toBe(false)
    expect(indexEnabled('false', 'https://example.com')).toBe(false)
  })
  it('uses a fixed public allowlist and query-free URLs', () => {
    expect(publicPage('/birthday/')).not.toBeNull()
    for (const path of ['/invite/secret', '/admin', '/account', '/constructor', '/offer', '/unknown', '/constructor?token=x', '/__proto__']) expect(privatePath(path)).toBe(true)
    const xml = sitemapXml('https://example.com', true)
    expect(Array.from(xml.matchAll(/<loc>([^<]+)<\/loc>/g), match => match[1])).toEqual([
      'https://example.com/', 'https://example.com/date', 'https://example.com/birthday',
      'https://example.com/march-8', 'https://example.com/february-23',
      'https://example.com/valentine', 'https://example.com/new-year', 'https://example.com/partners',
    ])
    expect(xml).not.toMatch(/invite|account|admin|constructor|offer/)
    expect(xml.match(/<loc>[^<]+<\/loc>/g)?.every(loc => !loc.includes("?"))).toBe(true)
    expect(sitemapXml('https://example.com', false)).not.toContain('<loc>')
    expect(robotsText(null, false)).toContain('Disallow: /\n')
    expect(robotsText('https://example.com', true)).toContain('Sitemap: https://example.com/sitemap.xml')
    expect(legacyRoutes['/meeting/originalnoe']).toBe('/constructor?category=meeting&template=meeting-evening')
  })
})
