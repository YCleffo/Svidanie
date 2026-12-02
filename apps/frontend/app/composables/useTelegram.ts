export interface TelegramInsets { top: number; right: number; bottom: number; left: number }
export interface TelegramWebApp {
  initData: string
  initDataUnsafe?: { start_param?: string; user?: { id?: number } }
  version?: string
  platform?: string
  viewportHeight?: number
  viewportStableHeight?: number
  safeAreaInset?: TelegramInsets
  contentSafeAreaInset?: TelegramInsets
  isVersionAtLeast?: (version: string) => boolean
  ready: () => void
  expand?: () => void
  requestFullscreen?: () => void
  onEvent?: (event: string, callback: () => void) => void
  offEvent?: (event: string, callback: () => void) => void
  openInvoice?: (url: string, callback?: (status: 'paid' | 'pending' | 'cancelled' | 'failed') => void) => void
  openTelegramLink?: (url: string) => void
  shareMessage?: (id: string, callback?: (sent: boolean) => void) => void
  requestWriteAccess?: (callback?: (granted: boolean) => void) => void
  BackButton?: {
    show: () => void
    hide: () => void
    onClick: (callback: () => void) => void
    offClick: (callback: () => void) => void
  }
}

export function useTelegram() {
  const active = useState('telegram:active', () => false)
  const status = useState<'idle' | 'loading' | 'authenticated' | 'error'>('telegram:status', () => 'idle')
  return { active, status }
}
