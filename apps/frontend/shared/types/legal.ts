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
}
