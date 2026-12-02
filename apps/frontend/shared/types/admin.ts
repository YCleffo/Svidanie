export interface AccountView { id: string, login: string, role: 'admin' }
export interface AdminAccount { id: string, login: string, active: boolean, locked_until: string | null }
export interface AdminOverview { accounts: number, active_accounts: number, active_sessions: number, audit_events: number, branding_revision: number }
export interface AuditEvent { id: string, actor_login: string, action: string, target: string, detail: string, created_at: string }
export interface AdminPage<T> { items: T[], total: number }

export interface AnalyticsDay { day: string, live_minor: number, test_minor: number, live_paid: number, test_paid: number, live_refunded_minor: number, test_refunded_minor: number, stars_xtr: number, stars_paid: number, stars_refunded_xtr: number }
export interface AdminAnalytics { start: string, end_exclusive: string, creators: number, live_minor: number, test_minor: number, live_paid: number, test_paid: number, live_refunded_minor: number, test_refunded_minor: number, stars_xtr: number, stars_paid: number, stars_refunded_xtr: number, pending: number, review: number, funnel: { created: number, published: number, opened: number, accepted: number, declined: number, finished: number }, daily: AnalyticsDay[] }
export interface CreatorSummary { id: string, invitations: number, orders: number, active_sessions: number }
