export const publicPages = {
  '/': { title: '', description: '', image: 'home', priority: '1.0' },
  '/date': { title: 'Онлайн-открытка на свидание', description: 'Создай личное приглашение на свидание с фотографиями, музыкой и выбором деталей встречи. Бесплатный предпросмотр, публикация по ссылке.', image: 'date', priority: '0.9' },
  '/birthday': { title: 'Онлайн-открытка с днём рождения', description: 'Поздравь именинника личной онлайн-открыткой: добавь пожелание, фото и музыку. Подготовь сюрприз заранее и отправь ссылку.', image: 'birthday', priority: '0.9' },
  '/march-8': { title: 'Онлайн-открытка с 8 Марта', description: 'Создай весеннюю открытку для близкого человека: цветы, личные пожелания и фотографии. Посмотри результат бесплатно.', image: 'spring', priority: '0.9' },
  '/february-23': { title: 'Онлайн-открытка с 23 Февраля', description: 'Поздравь его личной открыткой с фотографиями и пожеланиями.', image: 'defender', priority: '0.9' },
  '/valentine': { title: 'Онлайн-валентинка на 14 февраля', description: 'Создай личную валентинку с признанием в чувствах, фото и музыкой.', image: 'valentine', priority: '0.9' },
  '/partners': { title: 'Партнёрская программа', description: 'Подай заявку на участие в партнёрской программе и получи персональную ссылку после одобрения.', image: 'home', priority: '0.5' },
} as const
export type PublicPath = keyof typeof publicPages
export const legacyRoutes: Record<string, string> = {
  '/meeting': '/date', '/dr': '/birthday', '/8marta': '/march-8',
  '/meeting/oferta': '/offer', '/meeting/privacy': '/privacy',
  '/meeting/originalnoe': '/constructor?category=meeting&template=meeting-evening',
}
export function publicPage(path: string) {
  const normalized = path.replace(/\/+$/, '') || '/'
  return Object.prototype.hasOwnProperty.call(publicPages, normalized) ? publicPages[normalized as PublicPath] : null
}
export function siteOrigin(raw: unknown): string | null {
  if (typeof raw !== 'string' || !raw || /\s/.test(raw)) return null
  try {
    const url = new URL(raw)
    if (url.protocol !== 'https:' || url.username || url.password || url.pathname !== '/' || url.search || url.hash || url.port) return null
    if (!url.hostname.includes('.') || url.hostname === 'localhost' || /^\d+\.\d+\.\d+\.\d+$/.test(url.hostname)) return null
    return url.origin
  } catch { return null }
}
export function indexEnabled(raw: unknown, origin: string | null): boolean {
  return origin !== null && (raw === 'true' || raw === true)
}
export function privatePath(path: string) {
  return !publicPage(path)
}
export function sitemapXml(origin: string | null, enabled: boolean): string {
  const urls = enabled && origin ? Object.entries(publicPages).map(([path, entry]) => '<url><loc>' + origin + path + '</loc><priority>' + entry.priority + '</priority></url>').join('') : ''
  return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + '</urlset>\n'
}
export function robotsText(origin: string | null, enabled: boolean): string {
  // Private pages must be crawlable enough to observe their noindex header.
  // They are never linked from sitemap; only active invitation links have safe social metadata.
  return enabled && origin ? 'User-agent: *\nDisallow: /api/\nDisallow: /internal/\nSitemap: ' + origin + '/sitemap.xml\n' : 'User-agent: *\nDisallow: /\n'
}
