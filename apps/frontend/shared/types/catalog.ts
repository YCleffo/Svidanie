import type { BackgroundPolicy } from './background'
import type { ResponseMode } from '../utils/recipient-flow'

export type Theme = 'rose' | 'sage' | 'cream' | 'midnight' | 'lavender' | 'peach' | 'navy' | 'olive' | 'berry'
export type CategoryIcon = 'heart' | 'gift' | 'flower'
export type Animation = 'none' | 'fade' | 'unfold' | 'celebrate' | 'bloom'
export interface Category { id: string, label: string, description: string, icon: CategoryIcon, enabled: boolean, sort_order: number, revision: number }
export interface TemplateContent { label: string, title: string, message: string, themes: Theme[], default_theme: Theme, mode: ResponseMode, animation: Animation, background?: BackgroundPolicy }
export interface PublishedTemplate { id: string, category_id: string, content: TemplateContent, version: number }
export interface AdminTemplate { id: string, category_id: string, content: TemplateContent, revision: number, published_version: number | null, latest_version: number }
export interface PublicCatalog { categories: Category[], templates: PublishedTemplate[] }
export interface AdminCatalog { categories: Category[], templates: AdminTemplate[] }
export interface TemplateVersion { version: number, content: TemplateContent }
export const themeLabels: Record<Theme, string> = { rose: 'Розовый', sage: 'Шалфей', cream: 'Кремовый', midnight: 'Ночное небо', lavender: 'Лаванда', peach: 'Персиковый', navy: 'Стальной синий', olive: 'Оливковый', berry: 'Ягодный' }
export const animationLabels: Record<Animation, string> = { none: 'Без дополнительной анимации', fade: 'Плавное появление', unfold: 'Письмо из конверта', celebrate: 'Праздничное конфетти', bloom: 'Цветочное раскрытие' }
export const allThemes = Object.keys(themeLabels) as Theme[]
export const allAnimations = Object.keys(animationLabels) as Animation[]
