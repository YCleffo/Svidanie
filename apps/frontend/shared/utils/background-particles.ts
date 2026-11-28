import type { Background, Effect, Palette } from '../types/background'

const palettes: Record<Exclude<Palette, 'auto'>, string[]> = {
  pastel: ['#e5a4bb', '#c6b5e9', '#efc3a3', '#a8cfbd'],
  warm: ['#e98795', '#f0b37d', '#dd8c6e'], cool: ['#83bde1', '#b5d8ec', '#a4b9e8'],
  gold: ['#dbb45b', '#f2d89a', '#bca06e'], rainbow: ['#e986a4', '#91bde5', '#e7bf61', '#95c5a7', '#b29add'],
}
const auto: Record<Effect, Exclude<Palette, 'auto'>> = {
  none: 'pastel', snow: 'cool', hearts: 'warm', petals: 'pastel', flowers: 'pastel', confetti: 'rainbow',
  balloons: 'rainbow', stars: 'gold', sparkles: 'gold', bubbles: 'cool', autumn: 'warm', fireflies: 'gold',
}
export function particles(config: Background, mobile = false) {
  if (config.effect === 'none') return []
  const count = (mobile ? 6 : 10) * config.density
  const colors = palettes[config.palette === 'auto' ? auto[config.effect] : config.palette]
  const tiny = ['snow', 'sparkles', 'fireflies', 'stars'].includes(config.effect)
  const random = (index: number, salt: number) => ((Math.imul(index + 11, 2654435761 + salt * 7919) >>> 0) % 1009) / 1009
  return Array.from({ length: count }, (_, id) => {
    const duration = (10 + random(id, 3) * 13) / (config.speed * .35 + .3)
    return { id, style: {
      '--x': (random(id, 1) * 100).toFixed(2) + '%',
      '--size': (tiny ? 4 + random(id, 2) * 10 : 13 + random(id, 2) * 25).toFixed(1) + 'px',
      '--duration': duration.toFixed(2) + 's',
      '--delay': (-duration * random(id, 4)).toFixed(2) + 's',
      '--drift': (random(id, 5) * 100 - 50).toFixed(1) + 'px',
      '--rotation': (random(id, 6) * 280 - 140).toFixed(1) + 'deg',
      '--alpha': (config.opacity / 100 * (.35 + random(id, 7) * .65)).toFixed(2),
      '--particle-color': colors[id % colors.length]!,
    } }
  })
}
