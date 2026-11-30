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
  return { name: 'Loventra', logoUrl: '/brand/loventra.svg', faviconUrl: '/brand/loventra.svg', primaryColor: '#a43b54', description: 'Интерактивные открытки и приглашения', seoTitle: 'Loventra', contactEmail: null, supportTelegram: null, mediaEnabled: true }
}
