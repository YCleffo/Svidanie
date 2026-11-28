export interface PublicBranding {
  name: string | null
  logoUrl: string | null
  faviconUrl: string | null
  primaryColor: string
  description: string
  seoTitle: string | null
  contactEmail: string | null
  mediaEnabled: boolean
}

export interface BrandingView extends PublicBranding {
  revision: number
}

export function neutralBranding(): PublicBranding {
  return { name: null, logoUrl: null, faviconUrl: null, primaryColor: '#a43b54', description: 'Интерактивные открытки и приглашения', seoTitle: null, contactEmail: null, mediaEnabled: true }
}
