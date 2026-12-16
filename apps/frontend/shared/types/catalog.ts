import type { BackgroundPolicy } from './background'
import type { ResponseMode } from '../utils/recipient-flow'

export type BaseTheme = 'rose' | 'sage' | 'cream' | 'midnight' | 'lavender' | 'peach' | 'navy' | 'olive' | 'berry'
export type VividTheme = `${BaseTheme}-vivid`
export type Theme = BaseTheme | VividTheme
export type CategoryIcon = 'heart' | 'gift' | 'flower'
export type Animation = 'none' | 'fade' | 'unfold' | 'celebrate' | 'bloom'
export interface Category { id: string, label: string, description: string, icon: CategoryIcon, enabled: boolean, sort_order: number, revision: number }
export interface TemplateContent { label: string, title: string, message: string, themes: BaseTheme[], default_theme: BaseTheme, mode: ResponseMode, animation: Animation, background?: BackgroundPolicy }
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
export function vividTheme(theme: BaseTheme): VividTheme { return `${theme}-vivid` }
export function baseTheme(theme: Theme): BaseTheme { return theme.endsWith('-vivid') ? theme.slice(0, -6) as BaseTheme : theme as BaseTheme }
export const vividThemes: VividTheme[] = baseThemes.map(vividTheme)
export const allThemes: Theme[] = [...baseThemes, ...vividThemes]
export function themeAllowed(available: BaseTheme[], theme: Theme): boolean { return available.includes(baseTheme(theme)) }
export function themeOptions(available: BaseTheme[]): Theme[] { return available.flatMap(theme => [theme, vividTheme(theme)]) }
export const allAnimations = Object.keys(animationLabels) as Animation[]
