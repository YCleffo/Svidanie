export interface AccountView { id: string, login: string, role: 'admin', must_change_password?: boolean }
export interface AdminAccount { id: string, login: string, active: boolean, locked_until: string | null, telegram_linked?: boolean, must_change_password?: boolean }
export interface AdminOverview { accounts: number, active_accounts: number, active_sessions: number, audit_events: number, branding_revision: number }
export interface AuditEvent { id: string, actor_login: string, action: string, target: string, detail: string, created_at: string }
export interface AdminPage<T> { items: T[], total: number }

interface AnalyticsDay { day: string, live_minor: number, test_minor: number, live_paid: number, test_paid: number, live_refunded_minor: number, test_refunded_minor: number, stars_xtr: number, stars_paid: number, stars_refunded_xtr: number }
export interface ConversionFunnel { created: number, checkout: number, paid: number, paid_test: number, published: number, opened: number, accepted: number, declined: number, finished: number }
export interface TemplateConversion { template_id: string, funnel: ConversionFunnel }
export interface AdminAnalytics { start: string, end_exclusive: string, creators: number, live_minor: number, test_minor: number, live_paid: number, test_paid: number, live_refunded_minor: number, test_refunded_minor: number, stars_xtr: number, stars_paid: number, stars_refunded_xtr: number, pending: number, review: number, funnel: ConversionFunnel, daily: AnalyticsDay[], templates: TemplateConversion[], active_creators: number }
export interface CreatorSummary { id: string, display_name: string, username: string | null, review_login: string | null, review_expires_at: string | null, invitations: number, orders: number, active_sessions: number }

export interface AdminTelegramLink {
  available: boolean
  telegram_id: number | null
  username: string | null
  request_id: string | null
  status: 'idle' | 'pending' | 'confirmed'
  candidate_id: number | null
  candidate_username: string | null
  expires_at: string | null
}
