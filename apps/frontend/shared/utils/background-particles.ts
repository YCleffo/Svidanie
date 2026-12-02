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
// Each effect has its own size and timing; snow uses three depth bands.
const large = new Set<Effect>(['hearts', 'flowers', 'petals', 'autumn', 'balloons'])
export function particles(config: Background, mobile = false, height = 480, seed = 0) {
  if (config.effect === 'none') return []
  const big = large.has(config.effect)
  const count = (big ? (mobile ? 2 : 3) : (mobile ? 6 : 10)) * config.density
  const twinkle = config.effect === 'stars' || config.effect === 'sparkles'
  const colors = config.effect === 'sparkles' && config.palette === 'auto'
    ? ['#bd872c', '#d1a64d', '#c39242']
    : palettes[config.palette === 'auto' ? auto[config.effect] : config.palette]
  const tiny = ['snow', 'sparkles', 'fireflies', 'stars'].includes(config.effect)
  const random = (index: number, salt: number) => {
    let x = Math.imul(index + 1, 0x9e3779b1) ^ Math.imul(salt + 1, 0x85ebca6b) ^ seed
    x = Math.imul(x ^ (x >>> 16), 0x7feb352d)
    x = Math.imul(x ^ (x >>> 15), 0x846ca68b)
    return ((x ^ (x >>> 16)) >>> 0) / 4294967296
  }
  // Shuffle the phase bins independently of horizontal position.
  // Stratification avoids empty regions while eliminating diagonal rows.
  const phases = Array.from({ length: count }, (_, id) => id)
  for (let i = count - 1; i > 0; i--) {
    const j = Math.floor(random(i, 21) * (i + 1))
    ;[phases[i], phases[j]] = [phases[j]!, phases[i]!]
  }
  const travel = Math.max(1, height) + 160
  return Array.from({ length: count }, (_, id) => {
    const depth = id % 3
    const size = config.effect === 'snow'
      ? [3, 6, 10][depth]! + random(id, 2) * 3
      : big ? 36 + random(id, 2) * 28 : twinkle ? 10 + random(id, 2) * 9 : tiny ? 5 + random(id, 2) * 8 : 11 + random(id, 2) * 13
    const pace = config.effect === 'snow' ? [28, 48, 72][depth]! : big ? 90 : 75
    const speed = [.7, 1, 1.45][config.speed - 1]!
    const duration = twinkle ? (2.8 + random(id, 3) * 2.2) / speed : travel / (pace * (.85 + random(id, 3) * .4) * speed)
    const alpha = config.effect === 'snow' ? [.6, .82, 1][depth]! : .85 + random(id, 7) * .15
    const phase = (phases[id]! + .15 + random(id, 4) * .7) / count
    return { id, depth, style: {
      '--x': (5 + (id + .15 + random(id, 1) * .7) / count * 90).toFixed(2) + '%',
      '--size': size.toFixed(1) + 'px',
      '--y': (8 + random(id, 32) * 84).toFixed(2) + '%',
      '--duration': duration.toFixed(2) + 's',
      '--delay': (-duration * phase).toFixed(2) + 's',
      '--drift': ((random(id, 5) * 2 - 1) * (big ? 52 : 35)).toFixed(1) + 'px',
      '--rotation': ((id % 2 ? -1 : 1) * (90 + random(id, 6) * 180)).toFixed(1) + 'deg',
      '--alpha': (config.opacity / 100 * alpha).toFixed(2),
      '--particle-color': colors[id % colors.length]!,
    } }
  })
}
