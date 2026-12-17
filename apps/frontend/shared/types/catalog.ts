import type { BackgroundPolicy } from './background'
import type { ResponseMode } from '../utils/recipient-flow'

export type BaseTheme = 'rose' | 'sage' | 'cream' | 'midnight' | 'lavender' | 'peach' | 'navy' | 'olive' | 'berry'
export type VividTheme = `${BaseTheme}-vivid`
export type Theme = BaseTheme | VividTheme
export type CategoryIcon = 'heart' | 'gift' | 'flower'
export type Animation = 'none' | 'fade' | 'unfold' | 'celebrate' | 'bloom'
export interface Category { id: string, label: string, description: string, icon: CategoryIcon, enabled: boolean, sort_order: number, revision: number }
export interface TemplateColors { accent: string, surface: string, ink: string }
export interface TemplateContent { label: string, title: string, message: string, themes: BaseTheme[], default_theme: BaseTheme, mode: ResponseMode, animation: Animation, background?: BackgroundPolicy, colors?: TemplateColors | null }
export interface PublishedTemplate { id: string, category_id: string, content: TemplateContent, version: number }
export interface AdminTemplate { id: string, category_id: string, content: TemplateContent, revision: number, published_version: number | null, latest_version: number }
export interface PublicCatalog { categories: Category[], templates: PublishedTemplate[] }
export interface AdminCatalog { categories: Category[], templates: AdminTemplate[] }
export interface TemplateVersion { version: number, content: TemplateContent }
export const themeLabels: Record<Theme, string> = {
  rose: 'Розовый', sage: 'Шалфей', cream: 'Кремовый', midnight: 'Ночное небо', lavender: 'Лаванда', peach: 'Персиковый', navy: 'Стальной синий', olive: 'Оливковый', berry: 'Ягодный',
  'rose-vivid': 'Фуксия', 'sage-vivid': 'Изумрудный', 'cream-vivid': 'Янтарный', 'midnight-vivid': 'Индиго', 'lavender-vivid': 'Аметист', 'peach-vivid': 'Коралловый', 'navy-vivid': 'Лазурный', 'olive-vivid': 'Лаймовый', 'berry-vivid': 'Малиновый',
}
export const animationLabels: Record<Animation, string> = { none: 'Без дополнительной анимации', fade: 'Плавное появление', unfold: 'Письмо из конверта', celebrate: 'Праздничное конфетти', bloom: 'Цветочное раскрытие' }
export const baseThemes: BaseTheme[] = ['rose', 'sage', 'cream', 'midnight', 'lavender', 'peach', 'navy', 'olive', 'berry']
/** Card palette per base theme, mirrored from the card CSS; guards keep them in sync. */
export const themeCardColors: Record<BaseTheme, { surface: string, ink: string }> = {
  rose: { surface: '#f8e3e7', ink: '#80364a' },
  sage: { surface: '#dfe9df', ink: '#385740' },
  cream: { surface: '#f4e7d0', ink: '#755022' },
  midnight: { surface: '#252a48', ink: '#f7e6ba' },
  lavender: { surface: '#eae3f6', ink: '#594078' },
  peach: { surface: '#fbe4d8', ink: '#813f30' },
  navy: { surface: '#dce7f3', ink: '#294d76' },
  olive: { surface: '#e3e8d8', ink: '#485b35' },
  berry: { surface: '#f4dce5', ink: '#92264f' },
}
/** Inline card variables for a template-owned palette; empty when the theme palette is used. */
export function cardColorVars(colors: TemplateColors | null | undefined): Record<string, string> {
  if (!colors) return {}
  return {
    '--card-accent': colors.accent,
    '--card-bg': colors.surface,
    '--card-ink': colors.ink,
    '--paper': 'color-mix(in srgb, var(--card-accent) 12%, #fffcf7)',
  }
}
export function vividTheme(theme: BaseTheme): VividTheme { return `${theme}-vivid` }
export function baseTheme(theme: Theme): BaseTheme { return theme.endsWith('-vivid') ? theme.slice(0, -6) as BaseTheme : theme as BaseTheme }
export const vividThemes: VividTheme[] = baseThemes.map(vividTheme)
export const allThemes: Theme[] = [...baseThemes, ...vividThemes]
export function themeAllowed(available: BaseTheme[], theme: Theme): boolean { return available.includes(baseTheme(theme)) }
export function themeOptions(available: BaseTheme[]): Theme[] { return available.flatMap(theme => [theme, vividTheme(theme)]) }
export const allAnimations = Object.keys(animationLabels) as Animation[]
