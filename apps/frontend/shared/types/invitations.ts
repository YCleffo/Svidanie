import type { Background } from './background'
import type { Animation, CategoryIcon, TemplateColors, TemplateContent, Theme } from './catalog'
import type { GiftReply, RecipientAnswer, ScenarioSettings } from '../utils/recipient-flow'
import type { MediaKind } from '../utils/media-preview'

export interface InvitationContent extends ScenarioSettings { recipient: string, message: string, theme: Theme, background: Background }
export interface MeetingDetails { date: string, time: string, place: string, location: MeetingLocation | null }
export interface MeetingAgreement { version: number, status: 'pending' | 'confirmed' | 'cancelled', proposer: 'author' | 'recipient', fields: ('date' | 'time' | 'place')[], details: MeetingDetails, updated_at: string }
export interface InvitationMedia { id: string, kind: MediaKind }
export interface MeetingLocation { latitude: number, longitude: number, address: string, source: 'manual' | 'geoapify' }
export interface RecipientReply { location?: MeetingLocation | null, gift?: GiftReply | null, decision: 'accepted' | 'declined' | 'finished', answers: RecipientAnswer }
export interface Invitation { edit_credits: number, pending_payment: boolean, id: string, template_id: string, template_version: number, snapshot: { category_id: string, category_label: string, icon: CategoryIcon, template: TemplateContent }, content: InvitationContent, attachments: InvitationMedia[], status: 'draft' | 'published' | 'revoked', token: string | null, opens_at: string | null, pin_enabled: boolean, expires_at: string | null, revision: number, created_at: string, opened_at: string | null, response: RecipientReply | null, responded_at: string | null, meeting_agreement?: MeetingAgreement | null }
export interface InvitationAccess { server_time?: string, opens_at: string | null, state: 'ready' | 'scheduled' | 'pin_required', pin_question?: string, pin_digits?: number, hint?: string }
export interface PublicInvitation { category_id?: string | null, title: string, default_message: string, icon: CategoryIcon, animation: Animation, colors?: TemplateColors | null, content: InvitationContent, attachments: InvitationMedia[], responded: boolean, expires_at: string, meeting_agreement?: MeetingAgreement | null }
export interface AdminInvitation { id: string, creator_id: string, status: Invitation['status'], revision: number, created_at: string, opened_at: string | null, responded_at: string | null }
export const statusLabels: Record<Invitation['status'], string> = { draft: 'Черновик', published: 'Опубликовано', revoked: 'Ссылка отключена' }
export const replyLabels: Record<RecipientReply['decision'], string> = { accepted: 'Принято', declined: 'Отклонено', finished: 'Прочитано' }
