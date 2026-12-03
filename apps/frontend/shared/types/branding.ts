export interface PublicBranding {
  name: string | null
  logoUrl: string | null
  faviconUrl: string | null
  primaryColor: string
  description: string
  seoTitle: string | null
  contactEmail: string | null
  supportTelegram: string | null
  mediaEnabled: boolean
}

export interface BrandingView extends PublicBranding {
  revision: number
}

export function neutralBranding(): PublicBranding {
  return { name: 'Lovrenta', logoUrl: '/brand/lovrenta.svg', faviconUrl: '/brand/lovrenta.svg', primaryColor: '#a43b54', description: 'Интерактивные открытки и приглашения', seoTitle: 'Lovrenta', contactEmail: null, supportTelegram: null, mediaEnabled: true }
}
