export type ModerationStatus = 'pending' | 'approved' | 'rejected'
export interface PublicReview { id: string, alias: string, body: string, rating: number }
export interface Review extends PublicReview { status: ModerationStatus }
export interface Partner { id: string, code: string | null, description: string, status: ModerationStatus }
export interface Community { eligible: boolean, review: Review | null, partner: Partner | null, referred: number, conversions: number, has_referral: boolean }
export interface ModerationQueue { reviews: Review[], partners: Partner[], review_counts: Record<ModerationStatus, number>, reviews_more: boolean, partners_more: boolean, partners_total?: number }
export const communityStatus: Record<ModerationStatus, string> = { pending: 'На модерации', approved: 'Одобрено', rejected: 'Отклонено' }
