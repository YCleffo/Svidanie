export interface InstallationPublic {
  required: boolean
}

export interface InstallationStatus extends InstallationPublic {
  production: boolean
  vault_available: boolean
  telegram_configured: boolean
  telegram_username: string | null
  telegram_revision: number
  telegram_ready: boolean
  payments_configured: boolean
  payment_policy_ready: boolean
  legal_ready: boolean
  completed_at: string | null
}

export function setupDestination(path: string): string | undefined {
  const clean = path.replace(/\/+$/, '') || '/'
  if (['/setup', '/admin/login', '/admin/setup', '/admin/legal'].includes(clean)) return undefined
  return clean === '/admin' || clean.startsWith('/admin/') ? '/admin/setup' : '/setup'
}
