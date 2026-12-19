export interface PublicHomeFaqItem { id: string, question: string, answer: string }
export interface PublicHomeFaq { items: PublicHomeFaqItem[] }
export interface HomeFaqItem extends PublicHomeFaqItem {
  position: number
  active: boolean
  created_at: string
  updated_at: string
}
export interface HomeFaqInput { question: string, answer: string, position: number | null, active: boolean }