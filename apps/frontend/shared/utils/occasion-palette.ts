import type { CategoryIcon, Theme } from '../types/catalog'

export type Audience = 'her' | 'him'
export type Occasion = 'date' | 'birthday' | 'spring' | 'winter'
export function occasionKind(category: string, icon: CategoryIcon): Occasion {
  return category === 'new-year' ? 'winter' : icon === 'gift' ? 'birthday' : icon === 'flower' ? 'spring' : 'date'
}

type Palette = [accent: string, hover: string, soft: string, surface: string, ink: string]
const palettes: Record<Occasion, Record<Audience, Palette>> = {
  date: {
    her: ['#a94d68', '#903b55', '#f6e1e8', '#fcf7f8', '#86445a'],
    him: ['#386b68', '#2d5755', '#dcecea', '#f4f9f8', '#365e5b'],
  },
  birthday: {
    her: ['#80519e', '#694181', '#eee2f6', '#faf7fd', '#6e4788'],
    him: ['#976026', '#7e4d1c', '#f5e6d3', '#fdf9f3', '#805321'],
  },
  spring: {
    her: ['#b33268', '#942752', '#f8dce7', '#fff7fa', '#92375d'],
    him: ['#a7466d', '#8d375a', '#f3dfe8', '#fbf6f8', '#87405d'],
  },
  winter: {
    her: ['#3b719c', '#305c80', '#dcecf9', '#f3f9fe', '#365e81'],
    him: ['#325f8f', '#284e78', '#dce7f5', '#f1f6fc', '#34597d'],
  },
}
export function occasionPalette(occasion: Occasion, audience: Audience) {
  const [accent, hover, soft, surface, ink] = palettes[occasion][audience]
  return {
    '--occasion-accent': accent, '--occasion-hover': hover, '--occasion-soft': soft,
    '--occasion-surface': surface, '--occasion-ink': ink,
    '--brand-primary': accent, '--brand-foreground': '#ffffff', '--brand-ink': ink,
    '--page': surface, '--line': soft, '--muted': ink,
  }
}
export function preferredTheme(occasion: Occasion, audience: Audience, themes: Theme[]) {
  const preferences: Record<Occasion, Record<Audience, Theme[]>> = {
    date: { her: ['rose', 'peach', 'lavender'], him: ['sage', 'midnight', 'cream'] },
    birthday: { her: ['lavender', 'peach', 'rose'], him: ['cream', 'peach', 'midnight'] },
    spring: { her: ['rose', 'lavender', 'peach'], him: ['rose', 'lavender', 'cream'] },
    winter: { her: ['lavender', 'midnight', 'cream'], him: ['midnight', 'lavender', 'cream'] },
  }
  return preferences[occasion][audience].find(theme => themes.includes(theme))
}