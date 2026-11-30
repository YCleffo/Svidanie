import type { Ref } from 'vue'

// Preserve the sticky travel range when the preview's intrinsic height changes.
// The document remains the only scrolling container; no overlay or fixed preview.
export function useStableStickyPreview(
  grid: Readonly<Ref<HTMLElement | null>>,
  editor: Readonly<Ref<HTMLElement | null>>,
  preview: Readonly<Ref<HTMLElement | null>>,
  stage: Readonly<Ref<number>>,
  stageAnchor: Readonly<Ref<HTMLElement | null>>,
) {
  if (!import.meta.client) return

  watch([grid, editor, preview], ([container, left, right], _, onCleanup) => {
    if (!container || !left || !right) return
    const wide = window.matchMedia('(min-width: 760px)')
    const property = '--sticky-preview-min-height'
    let previousHeight = 0
    let previousGridHeight = 0
    let previousOutsideHeight = 0
    let previousScroll = window.scrollY
    let reserved = 0

    function remember() {
      previousHeight = right!.getBoundingClientRect().height
      previousGridHeight = container!.getBoundingClientRect().height
      previousOutsideHeight = document.documentElement.scrollHeight - previousGridHeight
      previousScroll = window.scrollY
    }

    function setReserve(height: number) {
      const next = Math.max(0, Math.ceil(height))
      if (next === reserved) return
      reserved = next
      if (next) container!.style.setProperty(property, next + 'px')
      else container!.style.removeProperty(property)
    }

    function naturalHeight() {
      return Math.max(left!.getBoundingClientRect().height, right!.getBoundingClientRect().height)
    }

    function stickyOffset() {
      const inset = Number.parseFloat(getComputedStyle(right!).top) || 0
      return Math.max(0, inset - container!.getBoundingClientRect().top)
    }

    function resize() {
      if (!wide.matches) {
        setReserve(0)
        remember()
        return
      }
      const height = right!.getBoundingClientRect().height
      // A sticky child can only travel as far as its parent's bottom allows.
      // Preserve the old travel offset rather than using the already-clamped
      // position after the browser has laid out the newly expanded content.
      const oldOffset = previousHeight
        ? Math.min(stickyOffset(), Math.max(0, previousGridHeight - previousHeight))
        : 0
      const scrollFloor = previousHeight
        ? window.scrollY + window.innerHeight - previousOutsideHeight
        : 0
      setReserve(Math.max(naturalHeight(), oldOffset + height, scrollFloor))
      remember()
    }

    function scroll() {
      if (wide.matches && window.scrollY < previousScroll && reserved) {
        // Reclaim temporary space when returning up the page. Never extend
        // the scroll range just because the user scrolls toward the bottom.
        const height = right!.getBoundingClientRect().height
        const scrollFloor = window.scrollY + window.innerHeight - previousOutsideHeight
        setReserve(Math.min(reserved, Math.max(naturalHeight(), stickyOffset() + height, scrollFloor)))
        remember()
      }
      previousScroll = window.scrollY
    }

    // Wizard navigation is not an in-stage resize: discard the previous
    // stage's sticky travel and scroll floor before measuring the new stage.
    const stopStage = watch(stage, () => {
      setReserve(0)
      previousHeight = 0
      previousGridHeight = 0
      previousOutsideHeight = 0
      const anchor = stageAnchor.value ?? container
      anchor.scrollIntoView({ block: 'start', behavior: 'instant' })
      remember()
    }, { flush: 'post' })

    const observer = new ResizeObserver(resize)
    observer.observe(left)
    observer.observe(right)
    wide.addEventListener('change', resize)
    window.addEventListener('resize', resize)
    window.addEventListener('scroll', scroll, { passive: true })
    resize()
    onCleanup(() => {
      stopStage()
      observer.disconnect()
      wide.removeEventListener('change', resize)
      window.removeEventListener('resize', resize)
      window.removeEventListener('scroll', scroll)
      container.style.removeProperty(property)
    })
  }, { immediate: true, flush: 'post' })
}
