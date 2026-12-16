import type { Background, Effect, Palette } from '../types/background'

const palettes: Record<Exclude<Palette, 'auto'>, string[]> = {
  pastel: ['#e5a4bb', '#c6b5e9', '#efc3a3', '#a8cfbd'],
  warm: ['#e98795', '#f0b37d', '#dd8c6e'], cool: ['#83bde1', '#b5d8ec', '#a4b9e8'],
  gold: ['#dbb45b', '#f2d89a', '#bca06e'], rainbow: ['#e986a4', '#91bde5', '#e7bf61', '#95c5a7', '#b29add'],
  'pastel-vivid': ['#ff4d8d', '#8b5cf6', '#ff8a3d', '#10b981'],
  'warm-vivid': ['#ff2e63', '#ff8a00', '#ff4d2e'],
  'cool-vivid': ['#009dff', '#38bdf8', '#2563eb'],
  'gold-vivid': ['#ffb703', '#ffd60a', '#f59e0b'],
  'rainbow-vivid': ['#ff2d87', '#0ea5e9', '#ffc300', '#00c875', '#8b5cf6'],
}
const auto: Record<Effect, Exclude<Palette, 'auto'>> = {
  none: 'pastel-vivid', snow: 'cool-vivid', hearts: 'warm-vivid', petals: 'pastel-vivid', flowers: 'pastel-vivid', confetti: 'rainbow-vivid',
  balloons: 'rainbow-vivid', stars: 'gold-vivid', sparkles: 'gold-vivid', bubbles: 'cool-vivid', autumn: 'warm-vivid', fireflies: 'gold-vivid',
}
export function backgroundColors(config: Pick<Background, 'effect' | 'palette'>): readonly string[] {
  return palettes[config.palette === 'auto' ? auto[config.effect] : config.palette]
}
// Each effect has its own size and timing; snow uses three depth bands.
const large = new Set<Effect>(['hearts', 'flowers', 'petals', 'autumn', 'balloons'])
export function particles(config: Background, mobile = false, height = 480, seed = 0) {
  if (config.effect === 'none') return []
  const big = large.has(config.effect)
  const sparkle = config.effect === 'sparkles'
  const count = (sparkle ? (mobile ? 12 : 18) : big ? (mobile ? 2 : 3) : (mobile ? 6 : 10)) * config.density
  const twinkle = config.effect === 'stars' || config.effect === 'sparkles'
  const colors = backgroundColors(config)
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
      : sparkle ? [14, 21, 29][depth]! + random(id, 2) * 9
      : big ? 36 + random(id, 2) * 28 : twinkle ? 10 + random(id, 2) * 9 : tiny ? 5 + random(id, 2) * 8 : 11 + random(id, 2) * 13
    const pace = config.effect === 'snow' ? [28, 48, 72][depth]! : big ? 90 : 75
    const speed = [.7, 1, 1.45][config.speed - 1]!
    const duration = twinkle ? ((sparkle ? 2.2 : 2.8) + random(id, 3) * (sparkle ? 3.2 : 2.2)) / speed : travel / (pace * (.85 + random(id, 3) * .4) * speed)
    const alpha = config.effect === 'snow' ? [.6, .82, 1][depth]! : .85 + random(id, 7) * .15
    const phase = (phases[id]! + .15 + random(id, 4) * .7) / count
    return { id, depth, style: {
      '--x': (5 + (id + .15 + random(id, 1) * .7) / count * 90).toFixed(2) + '%',
      '--size': size.toFixed(1) + 'px',
      '--y': (8 + random(id, 32) * 84).toFixed(2) + '%',
      '--duration': duration.toFixed(3) + 's',
      '--delay': (-duration * phase).toFixed(3) + 's',
      '--drift': ((random(id, 5) * 2 - 1) * (big ? 52 : 35)).toFixed(1) + 'px',
      '--rotation': ((id % 2 ? -1 : 1) * (90 + random(id, 6) * 180)).toFixed(1) + 'deg',
      '--alpha': (config.opacity / 100 * alpha).toFixed(2),
      '--particle-color': colors[id % colors.length]!,
    } }
  })
}


// Reserve the complete animated footprint (scale, rotation, glow and drift).
// Each sparkle owns its cell for the entire animation, not just at spawn.
export function spaceTwinkles(items: ReturnType<typeof particles>, width: number, height: number) {
  if (!items.length || width <= 0 || height <= 0) return []
  const gap = 4, minimumSize = 10
  // Conservative radius includes rotation, the upward 5px motion and glow.
  const radius = (size: number) => size * .82 + 10
  const minCell = radius(minimumSize) * 2 + gap
  const columns = Math.max(1, Math.floor(width / minCell))
  const rows = Math.max(1, Math.floor(height / minCell))
  const count = Math.min(items.length, columns * rows)
  let cols = 1, best = 0
  for (let candidate = 1; candidate <= count; candidate++) {
    const rowCount = Math.ceil(count / candidate)
    const cell = Math.min(width / candidate, height / rowCount)
    if (cell > best) { best = cell; cols = candidate }
  }
  const rowCount = Math.ceil(count / cols)
  const cellW = width / cols, cellH = height / rowCount
  const maxSize = (Math.min(cellW, cellH) / 2 - gap / 2 - 10) / .82
  if (maxSize < minimumSize) return []
  // Independent seeded order prevents a visible correlation with animation phase.
  const ordered = [...items].sort((a, b) => parseFloat(a.style['--y']) - parseFloat(b.style['--y']))
  return ordered.slice(0, count).map((item, index) => {
    const size = Math.floor(Math.min(parseFloat(item.style['--size']), maxSize) * 10) / 10
    const inset = radius(size) + gap / 2
    const jitterX = (parseFloat(item.style['--x']) / 100 - .5) * 2
    const jitterY = (parseFloat(item.style['--y']) / 100 - .5) * 2
    const x = (index % cols + .5) * cellW + jitterX * Math.max(0, cellW / 2 - inset)
    const y = (Math.floor(index / cols) + .5) * cellH + jitterY * Math.max(0, cellH / 2 - inset)
    return { ...item, style: { ...item.style, '--x': x.toFixed(3) + 'px', '--y': y.toFixed(3) + 'px', '--size': size.toFixed(1) + 'px', '--drift': '0px' } }
  })
}
