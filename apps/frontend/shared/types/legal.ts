export type LegalSlug = 'offer' | 'privacy' | 'cookies' | 'consent'
export interface LegalInput {
  title: string
  notice: string
  body: string
  effective_on: string
}
export interface LegalRevision extends LegalInput {
  id: string
  slug: LegalSlug
  created_at: string
  published_at: string | null
  published_html: string | null
  published_title: string | null
  published_notice: string | null
  variable_snapshot: Record<string, string | null> | null
}
export interface LegalContent extends LegalInput { legacy?: boolean }
export interface PublicLegalRevision extends LegalContent {
  id: string
  slug: LegalSlug
  created_at: string
  published_at: string
}
export interface LegalVariable {
  id: string
  label: string
  description: string
  category: string
  source: string
  required: boolean
  absent: string
  value: string | null
  custom?: boolean
}
export interface CustomVariableInput { token: string, value: string }
export interface LegalRefreshItem {
  slug: LegalSlug
  status: 'published' | 'failed'
  detail: string | null
  uses_tariff: boolean
  uses_addons: boolean
}
export interface LegalRefreshResult { items: LegalRefreshItem[] }
export interface LegalIssues { unknown: string[], invalid_links: string[], split_tokens: string[], missing: string[] }
export interface LegalPreview extends LegalIssues { document: LegalContent, fingerprint: string }
