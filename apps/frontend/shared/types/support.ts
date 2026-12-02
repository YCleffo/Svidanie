export type SupportStatus = 'waiting_operator' | 'waiting_user' | 'closed'
export type SupportCategory = 'general' | 'payment' | 'technical' | 'privacy'
export interface SupportTicket {
  id: string
  subject: string
  category: SupportCategory
  status: SupportStatus
  assigned_to: string | null
  created_at: string
  updated_at: string
  creator_id?: string
  creator_name?: string
}
export interface SupportAttachment {
  id: string
  name: string
  mime: string
  size: number
}
export interface SupportMessage {
  id: string
  request_id: string
  sender: 'user' | 'operator'
  body: string
  created_at: string
  attachments: SupportAttachment[]
}
export interface SupportThread {
  ticket: SupportTicket
  messages: SupportMessage[]
}
