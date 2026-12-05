import type { Ref } from 'vue'
import type { OpeningEffect } from '#shared/utils/recipient-flow'

interface OpeningDemoOptions {
  root: Readonly<Ref<HTMLElement | null>>
  flowContent: Readonly<Ref<HTMLElement | null>>
  demoStage: Readonly<Ref<HTMLElement | null>>
  motionPaused: Readonly<Ref<boolean>>
  isActive: () => boolean
  canStart: () => boolean
  clearBurst: () => void
}

export function useOpeningDemo({ root, flowContent, demoStage, motionPaused, isActive, canStart, clearBurst }: OpeningDemoOptions) {
  // The demonstration has its own scene and burst. Never mutate the actual
  // step, answers, timer, preference index or live request state.
  const demoVisible = ref(false)
  const demoRunning = ref(false)
  const demoFading = ref(false)
  const demoOpened = ref(false)
  const demoEffect = ref<OpeningEffect>('confetti')
  const demoBurst = ref(0)
  const demoOrigin = ref<{ x: number, y: number }>()
  const demoHeight = ref<number>()
  let demoRequest = 0
  let demoTimer: ReturnType<typeof setTimeout> | undefined
  let finishWait: (() => void) | undefined
  let savedScroll: { element: HTMLElement, top: number } | undefined
  function interruptDemo() {
    demoRequest++
    if (demoTimer) clearTimeout(demoTimer)
    demoTimer = undefined
    finishWait?.()
    finishWait = undefined
  }
  function demoWait(ms: number) {
    return new Promise<void>(resolve => {
      finishWait = resolve
      demoTimer = setTimeout(() => {
        demoTimer = undefined
        finishWait = undefined
        resolve()
      }, ms)
    })
  }
  function restoreDemoScroll() {
    if (savedScroll) savedScroll.element.scrollTop = savedScroll.top
  }
  function cancelOpeningDemo() {
    interruptDemo()
    demoBurst.value = 0
    demoVisible.value = false
    demoRunning.value = false
    demoFading.value = false
    demoOpened.value = false
    demoHeight.value = undefined
    const saved = savedScroll
    savedScroll = undefined
    if (saved) void nextTick(() => { if (!demoRunning.value) saved.element.scrollTop = saved.top })
  }
  async function previewOpeningEffect(effect: OpeningEffect) {
    if (!canStart() || !isActive() || motionPaused.value || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    interruptDemo()
    const request = demoRequest
    const current = () => request === demoRequest
    if (!demoRunning.value) {
      demoHeight.value = flowContent.value?.offsetHeight
      const element = root.value?.closest<HTMLElement>('.live-preview-body')
      if (element) savedScroll = { element, top: element.scrollTop }
    }
    demoRunning.value = true
    clearBurst()
    demoFading.value = true
    await demoWait(180)
    if (!current()) return
    demoBurst.value = 0
    demoOpened.value = false
    demoEffect.value = effect
    demoVisible.value = true
    await nextTick()
    if (!current()) return
    if (savedScroll) savedScroll.element.scrollTop = 0
    demoFading.value = false
    await demoWait(220)
    if (!current()) return
    const stage = demoStage.value?.getBoundingClientRect()
    const envelope = demoStage.value?.querySelector('.opening-envelope')?.getBoundingClientRect()
    demoOrigin.value = stage && envelope ? { x: envelope.left + envelope.width / 2 - stage.left, y: envelope.top + envelope.height * .32 - stage.top } : undefined
    demoOpened.value = true
    if (effect !== 'none') demoBurst.value = request
    await demoWait(effect === 'balloons' ? 1900 : effect === 'none' ? 650 : 1450)
    if (!current()) return
    demoFading.value = true
    await demoWait(180)
    if (!current()) return
    demoBurst.value = 0
    demoVisible.value = false
    demoHeight.value = undefined
    await nextTick()
    if (!current()) return
    restoreDemoScroll()
    demoFading.value = false
    await demoWait(180)
    if (!current()) return
    demoRunning.value = false
    demoOpened.value = false
    savedScroll = undefined
  }
  watch(isActive, active => { if (!active) cancelOpeningDemo() })
  watch(motionPaused, paused => { if (paused) cancelOpeningDemo() })
  let demoMotion: MediaQueryList | undefined
  function onDemoMotionChange() { if (demoMotion?.matches) cancelOpeningDemo() }
  onMounted(() => {
    demoMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
    demoMotion.addEventListener('change', onDemoMotionChange)
  })
  onBeforeUnmount(() => {
    demoMotion?.removeEventListener('change', onDemoMotionChange)
    cancelOpeningDemo()
  })

  return {
    demoVisible,
    demoRunning,
    demoFading,
    demoOpened,
    demoEffect,
    demoBurst,
    demoOrigin,
    demoHeight,
    cancelOpeningDemo,
    previewOpeningEffect,
  }
}
