// A single delegated pointer listener and an on-demand animation loop.
interface Point { x: number, y: number }
interface Magnetic {
  host: HTMLElement
  motion: HTMLElement
  position: Point
  target: Point
  velocity: Point
  settleAt: number | null
  originalTranslate: string
  originalTransform: string
  originalWillChange: string
}
const selector = '[data-magnetic], .ui-button, .landing-category, .template-style, .category-card, .option-button, .theme-button, .ambient-option, .cookie-actions button'
const clamp = (value: number, limit: number) => Math.max(-limit, Math.min(limit, value))
const settleDelay = 120

// Snap the actual painted origin, not just its displacement, to the device grid.
// Pick a grid point inside the original travel bounds.
function pixelTarget(origin: number, target: number, min: number, max: number, dpr: number) {
  const first = Math.ceil((origin + min) * dpr - 1e-6)
  const last = Math.floor((origin + max) * dpr + 1e-6)
  if (first > last) return target
  return Math.max(first, Math.min(last, Math.round((origin + target) * dpr))) / dpr - origin
}

function settledTarget(state: Magnetic): Point {
  const bounds = state.motion.getBoundingClientRect()
  const x = bounds.left - state.position.x
  const y = bounds.top - state.position.y
  const cap = limits(state.host)
  const dpr = window.devicePixelRatio || 1
  const minX = Math.max(-cap.x, Math.min(0, -x))
  const maxX = Math.min(cap.x, Math.max(0, document.documentElement.clientWidth - x - bounds.width))
  return {
    x: pixelTarget(x, state.target.x, minX, maxX, dpr),
    y: pixelTarget(y, state.target.y, -cap.y, cap.y, dpr),
  }
}
const compactSelector = '.option-button, .theme-button, .template-style, .category-card, .landing-category, .ambient-option, .constructor-shell .ui-button, .cookie-actions button'
function limits(host: HTMLElement) {
  if (host.matches('.admin-nav a')) return { strength: .025, x: 2, y: 1 }
  if (host.matches('.faq-item')) return { strength: .035, x: 4, y: 2 }
  if (host.matches('.base-segmented, .player-controls button')) return { strength: .04, x: 2, y: 2 }
  if (host.matches(compactSelector)) return { strength: .025, x: 1.5, y: 1.5 }
  if (host.matches('.landing-card-host, .local-media-preview')) return { strength: .055, x: 5, y: 5 }
  return { strength: .12, x: 12, y: 7 }
}

// Analytic critically damped spring: gradual acceleration and continuous velocity on retarget.
function spring(position: number, velocity: number, target: number, dt: number, duration: number) {
  const omega = 1 / duration
  const displacement = position - target
  const impulse = velocity + omega * displacement
  const decay = Math.exp(-omega * dt)
  return {
    position: target + (displacement + impulse * dt) * decay,
    velocity: (velocity - omega * impulse * dt) * decay,
  }
}

export default defineNuxtPlugin((nuxtApp) => {
  const paused = useState('ambient-disabled', () => false)
  const media = matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)')
  const states = new Map<HTMLElement, Magnetic>()
  let active: Magnetic | undefined
  let frame = 0
  let previous = 0

  function clear(state: Magnetic) {
    state.motion.style.translate = state.originalTranslate
    if (state.host.matches('.admin-nav a')) state.motion.style.transform = state.originalTransform
    state.motion.style.willChange = state.originalWillChange
    states.delete(state.host)
  }
  function reset() {
    cancelAnimationFrame(frame)
    frame = 0; previous = 0; active = undefined
    for (const state of states.values()) clear(state)
  }
  function tick(now: number) {
    frame = 0
    const dt = previous ? Math.min(32, now - previous) : 0
    previous = now
    let moving = false
    for (const state of states.values()) {
      if (!state.host.isConnected || !state.motion.isConnected) {
        clear(state)
        if (active === state) active = undefined
        continue
      }
      if (state === active && state.settleAt !== null) {
        if (now >= state.settleAt) {
          state.target = settledTarget(state)
          state.settleAt = null
        } else moving = true
      }
      const duration = state === active ? 75 : 95
      const x = spring(state.position.x, state.velocity.x, state.target.x, dt, duration)
      const y = spring(state.position.y, state.velocity.y, state.target.y, dt, duration)
      const cap = limits(state.host)
      state.position = { x: clamp(x.position, cap.x), y: clamp(y.position, cap.y) }
      state.velocity = {
        x: state.position.x === x.position ? x.velocity : 0,
        y: state.position.y === y.position ? y.velocity : 0,
      }
      const adminFace = state.host.matches('.admin-nav a')
      const epsilon = .005
      const done = Math.abs(state.target.x - state.position.x) < epsilon && Math.abs(state.target.y - state.position.y) < epsilon
        && Math.abs(state.velocity.x) < .001 && Math.abs(state.velocity.y) < .001
      if (done) {
        state.position = { ...state.target }
        state.velocity = { x: 0, y: 0 }
        if (state !== active) { clear(state); continue }
      } else moving = true
      if (adminFace) {
        // Paint the entire face together, including its background and text.
        state.motion.style.willChange = state.originalWillChange && state.originalWillChange !== 'auto' ? state.originalWillChange + ', transform' : 'transform'
        state.motion.style.transform = 'translate3d(' + state.position.x.toFixed(5) + 'px, ' + state.position.y.toFixed(5) + 'px, 0)'
      } else {
        state.motion.style.willChange = state.originalWillChange && state.originalWillChange !== 'auto' ? state.originalWillChange + ', translate' : 'translate'
        state.motion.style.translate = state.position.x.toFixed(5) + 'px ' + state.position.y.toFixed(5) + 'px'
      }
    }
    if (moving) frame = requestAnimationFrame(tick)
    else previous = 0
  }
  function schedule() { if (!frame) frame = requestAnimationFrame(tick) }
  function release() {
    if (active) { active.target = { x: 0, y: 0 }; active.settleAt = null; active = undefined; schedule() }
  }
  function pointer(event: PointerEvent) {
    if (event.pointerType !== 'mouse' || !media.matches || paused.value || document.hidden) {
      reset(); return
    }
    const element = event.target instanceof Element ? event.target : null
    if (element?.closest('.admin-layout') && !element.closest('.admin-nav')) { release(); return }
    // Grouped decorations and their button share one translation and a stable hit area.
    const group = element?.closest<HTMLElement>('[data-magnetic-group]')
    let host = group ?? element?.closest<HTMLElement>(selector)
    // FAQ hit testing uses stationary layout boxes, never the translated faces.
    const faq = element?.closest<HTMLElement>('.faq-list')
    if (faq) {
      host = Array.from(faq.querySelectorAll<HTMLElement>('.faq-item')).find(item => {
        const rect = item.getBoundingClientRect()
        return event.clientX >= rect.left && event.clientX <= rect.right
          && event.clientY >= rect.top && event.clientY <= rect.bottom
      })
    }
    const adminNav = element?.closest<HTMLElement>('.admin-nav')
    if (adminNav) {
      host = Array.from(adminNav.querySelectorAll<HTMLElement>('a[data-magnetic]')).find(item => {
        const rect = item.getBoundingClientRect()
        return event.clientX >= rect.left && event.clientX <= rect.right
          && event.clientY >= rect.top && event.clientY <= rect.bottom
      })
    }
    // A translated control must not lose hover simply because it moved under the cursor.
    // Keep the original layout rectangle as a hit area until the pointer actually leaves it.
    if (!host && !faq && !adminNav && active?.host.isConnected) {
      const bounds = active.host.getBoundingClientRect()
      const own = active.motion === active.host ? active.position : { x: 0, y: 0 }
      const x = event.clientX - bounds.left + own.x
      const y = event.clientY - bounds.top + own.y
      if (x >= 0 && x <= bounds.width && y >= 0 && y <= bounds.height) host = active.host
    }
    if (!host || host.matches(':disabled, [aria-disabled="true"]') || host.closest('[inert]')) {
      release(); return
    }
    if (active?.host !== host) {
      release()
      const motion = host.querySelector<HTMLElement>('[data-magnetic-motion]') ?? host
      active = states.get(host) ?? {
        host, motion, position: { x: 0, y: 0 }, target: { x: 0, y: 0 }, velocity: { x: 0, y: 0 },
        settleAt: null, originalTranslate: motion.style.translate,
        originalTransform: motion.style.transform, originalWillChange: motion.style.willChange,
      }
      states.set(host, active)
    }
    // An accordion's answer changes its height, but not its magnetic origin.
    const fixedAnchor = host.querySelector<HTMLElement>('[data-magnetic-anchor]')
    const anchor = fixedAnchor ?? (host.matches('.base-segmented') ? host.querySelector<HTMLElement>('label[data-selected="true"]') ?? host : host)
    const bounds = anchor.getBoundingClientRect()
    if (!bounds.width || !bounds.height) { release(); return }
    const own = active.motion.contains(anchor) ? active.position : { x: 0, y: 0 }
    const x = bounds.left - own.x
    const y = bounds.top - own.y
    const cap = limits(host)
    active.settleAt = performance.now() + settleDelay
    if (host.matches('.landing-card-host, .admin-nav a')) {
      const region = host.getBoundingClientRect()
      const edge = Math.min(event.clientX - region.left, region.right - event.clientX, event.clientY - region.top, region.bottom - event.clientY)
      const t = Math.max(0, Math.min(1, edge / 12))
      const weight = t * t * (3 - 2 * t)
      active.target = {
        x: cap.x * Math.tanh((event.clientX - x - bounds.width / 2) / (bounds.width * .25)) * weight,
        y: cap.y * Math.tanh((event.clientY - y - bounds.height / 2) / (bounds.height * .25)) * weight,
      }
      schedule()
      return
    }
    if (host.matches('.faq-item')) {
      const region = host.getBoundingClientRect()
      // Fade to zero at the fixed card edges so crossing gaps cannot switch
      // directly between opposing displacements. Smooth saturation avoids plateaus.
      const distance = Math.min(event.clientY - region.top, region.bottom - event.clientY)
      const t = Math.max(0, Math.min(1, distance / 10))
      const weight = t * t * (3 - 2 * t)
      active.target = {
        x: Math.max(-Math.max(0, region.left), Math.min(Math.max(0, document.documentElement.clientWidth - region.right), cap.x * Math.tanh((event.clientX - x - bounds.width / 2) / (bounds.width * .13)) * weight)),
        y: cap.y * Math.tanh((event.clientY - y - bounds.height / 2) / (bounds.height * .5)) * weight,
      }
      schedule()
      return
    }
    // Compact controls must stay within their own grid gaps even during retargeting.
    const strength = cap.strength
    active.target = {
      x: Math.max(-Math.max(0, x), Math.min(Math.max(0, document.documentElement.clientWidth - x - bounds.width), clamp((event.clientX - x - bounds.width / 2) * strength, cap.x))),
      y: clamp(((fixedAnchor ? Math.max(0, Math.min(bounds.height, event.clientY - y)) : event.clientY - y) - bounds.height / 2) * strength, cap.y),
    }
    schedule()
  }
  function leave(event: PointerEvent) { if (!event.relatedTarget) release() }

  document.addEventListener('pointermove', pointer, { passive: true })
  document.addEventListener('pointerout', leave, { passive: true })
  document.addEventListener('pointercancel', reset)
  document.addEventListener('visibilitychange', reset)
  window.addEventListener('blur', reset)
  window.addEventListener('scroll', reset, { passive: true, capture: true })
  window.addEventListener('resize', reset)
  media.addEventListener('change', reset)
  watch(paused, reset, { flush: 'sync' })
  nuxtApp.hook('page:start', reset)
  if (import.meta.hot) import.meta.hot.dispose(() => {
    reset()
    document.removeEventListener('pointermove', pointer)
    document.removeEventListener('pointerout', leave)
    document.removeEventListener('pointercancel', reset)
    document.removeEventListener('visibilitychange', reset)
    window.removeEventListener('blur', reset)
    window.removeEventListener('scroll', reset, true)
    window.removeEventListener('resize', reset)
    media.removeEventListener('change', reset)
  })
})
