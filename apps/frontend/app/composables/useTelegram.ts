export interface TelegramInsets { top: number; right: number; bottom: number; left: number }
type TelegramEventHandler<Event extends string> = Event extends 'shareMessageFailed'
  ? (event: { error: string }) => void
  : () => void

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
  onEvent?: <Event extends string>(event: Event, callback: TelegramEventHandler<Event>) => void
  offEvent?: <Event extends string>(event: Event, callback: TelegramEventHandler<Event>) => void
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

type TelegramShareStatus = 'sent' | 'cancelled' | 'expired' | 'failed' | 'unconfirmed'

export function sendPreparedTelegramMessage(app: TelegramWebApp, id: string, signal: AbortSignal): Promise<TelegramShareStatus> {
  const send = app.shareMessage
  if (signal.aborted) return Promise.resolve('unconfirmed')
  if (!send) return Promise.resolve('failed')
  return new Promise(resolve => {
    let failure: string | undefined
    let finished = false
    const onFailure = ({ error }: { error: string }) => { failure = error }
    const unconfirmed = () => finish('unconfirmed')
    const timeout = setTimeout(unconfirmed, 120_000)
    function finish(status: TelegramShareStatus) {
      if (finished) return
      finished = true
      clearTimeout(timeout)
      signal.removeEventListener('abort', unconfirmed)
      app.offEvent?.('shareMessageFailed', onFailure)
      resolve(status)
    }
    signal.addEventListener('abort', unconfirmed, { once: true })
    try {
      app.onEvent?.('shareMessageFailed', onFailure)
      send.call(app, id, sent => {
        if (sent) finish('sent')
        // The SDK calls back with false before emitting the failure reason in the same turn.
        else queueMicrotask(() => finish(failure === 'USER_DECLINED' ? 'cancelled' : failure === 'MESSAGE_EXPIRED' ? 'expired' : 'failed'))
      })
    } catch {
      finish('failed')
    }
  })
}

export function useTelegram() {
  const active = useState('telegram:active', () => false)
  const status = useState<'idle' | 'loading' | 'authenticated' | 'error'>('telegram:status', () => 'idle')
  return { active, status }
}
