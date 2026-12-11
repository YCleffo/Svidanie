export interface InstallationPublic {
  required: boolean
  preview?: boolean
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
  executor_ready: boolean
  branding_ready: boolean
  tariffs_ready: boolean
  payments_approved: boolean
  public_since: string | null
  completed_at: string | null
}

export const setupAdminPages = ['/admin/setup', '/admin/executor', '/admin/branding', '/admin/payments', '/admin/legal']

export function setupDestination(path: string): string | undefined {
  const clean = path.replace(/\/+$/, '') || '/'
  if (['/setup', '/admin/login', ...setupAdminPages].includes(clean)) return undefined
  return clean === '/admin' || clean.startsWith('/admin/') ? '/admin/setup' : '/setup'
}
