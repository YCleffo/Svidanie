export type LandingVideoKind = 'meeting' | 'birthday' | 'spring'
export type LandingVideos = Record<LandingVideoKind, string | null>
export const defaultLandingVideos = (): LandingVideos => ({ meeting: '/demos/meeting.mp4', birthday: '/demos/birthday.mp4', spring: '/demos/spring.mp4' })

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
  landingVideos: LandingVideos
}

export interface BrandingView extends PublicBranding {
  revision: number
  hiddenLandingVideoSources?: Partial<LandingVideos>
}

export function neutralBranding(): PublicBranding {
  return { name: 'Lovrenta', logoUrl: '/brand/Lovrenta-transparent.svg', faviconUrl: '/brand/Lovrenta-transparent.svg', primaryColor: '#a43b54', description: 'Интерактивные открытки и приглашения', seoTitle: 'Lovrenta', contactEmail: null, supportTelegram: null, mediaEnabled: true, landingVideos: defaultLandingVideos() }
}
