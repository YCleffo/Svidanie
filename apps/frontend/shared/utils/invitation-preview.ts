import { defaultBackground, type Background } from '../types/background'
import { vividTheme, type Animation, type Category, type CategoryIcon, type PublishedTemplate, type TemplateColors, type Theme } from '../types/catalog'

export interface PreviewDraft {
  category: string
  templateId: string
  version: number
  theme: Theme
  icon: CategoryIcon
  title: string
  defaultMessage: string
  animation: Animation
  background: Background
  colors: TemplateColors | null
  recipient: string
  message: string
}

export function createPreviewDraft(template?: PublishedTemplate, category?: Category): PreviewDraft {
  return { category: category?.id ?? '', templateId: template?.id ?? '', version: template?.version ?? 0, theme: vividTheme(template?.content.default_theme ?? 'rose'), icon: category?.icon ?? 'heart', title: template?.content.title ?? 'Личное послание', defaultMessage: template?.content.message ?? '', animation: template?.content.animation ?? 'none', background: { ...(template?.content.background?.default ?? defaultBackground()) }, colors: template?.content.colors ?? null, recipient: '', message: '' }
}

export function previewTitle(draft: PreviewDraft): string {
  const name = draft.recipient.trim()
  return name ? name + ', ' + draft.title.toLocaleLowerCase('ru') : draft.title
}
