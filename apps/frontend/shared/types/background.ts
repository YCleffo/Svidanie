export const effectLabels = {
  none: 'Без эффекта', snow: 'Снег', hearts: 'Сердечки', petals: 'Лепестки',
  flowers: 'Цветы', confetti: 'Конфетти', balloons: 'Шары', stars: 'Звёзды',
  sparkles: 'Искры', bubbles: 'Пузырьки', autumn: 'Листья', fireflies: 'Светлячки',
} as const
export type Effect = keyof typeof effectLabels
export const effects = Object.keys(effectLabels) as Effect[]
export const paletteLabels = {
  auto: 'По эффекту', pastel: 'Пастель', warm: 'Тёплая', cool: 'Холодная', gold: 'Золотая', rainbow: 'Разноцветная',
  'pastel-vivid': 'Неоновая', 'warm-vivid': 'Огненная', 'cool-vivid': 'Ледяная', 'gold-vivid': 'Янтарная', 'rainbow-vivid': 'Калейдоскоп',
} as const
export type Palette = keyof typeof paletteLabels
export interface Background { effect: Effect, density: number, speed: number, opacity: number, palette: Palette }
export interface BackgroundPolicy { effects: Effect[], default: Background, max_density: number, max_speed: number, max_opacity: number }
export function defaultBackground(): Background { return { effect: 'none', density: 2, speed: 2, opacity: 50, palette: 'auto' } }
export function defaultPolicy(): BackgroundPolicy { return { effects: ['none'], default: defaultBackground(), max_density: 3, max_speed: 3, max_opacity: 80 } }
