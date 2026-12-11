import type { Ref } from 'vue'

export function useConstructorPreview(
  previewDialog: Readonly<Ref<HTMLDialogElement | null>>,
  previewPanel: Readonly<Ref<HTMLElement | null>>,
) {
  const mobile = ref(false)
  const previewOpen = ref(false)
  const dragOffset = ref(0)
  const dragging = ref(false)
  const hasDragged = ref(false)
  const previewClosing = ref(false)
  const backdropOpacity = ref(1)
  let closeTimer: ReturnType<typeof setTimeout> | undefined
  let dragPointer: number | null = null
  let dragStartY = 0
  let dragStartX = 0
  function resetPreviewDrag() {
    dragPointer = null
    dragging.value = false
    dragOffset.value = 0
    backdropOpacity.value = 1
  }
  function startPreviewDrag(event: PointerEvent) {
    if (!mobile.value || !previewOpen.value || previewClosing.value || !event.isPrimary || event.button !== 0 || dragPointer !== null) return
    if ((event.target as HTMLElement).closest('button, a, input')) return
    dragPointer = event.pointerId
    dragStartY = event.clientY
    dragStartX = event.clientX
    dragging.value = true
    hasDragged.value = true
    const target = event.currentTarget as HTMLElement
    target.setPointerCapture(event.pointerId)
    event.preventDefault()
  }
  function movePreviewDrag(event: PointerEvent) {
    if (dragPointer !== event.pointerId) return
    const dy = event.clientY - dragStartY
    const dx = event.clientX - dragStartX
    if (Math.abs(dx) > 35 && Math.abs(dx) > Math.abs(dy)) { resetPreviewDrag(); return }
    dragOffset.value = Math.max(0, dy)
    backdropOpacity.value = Math.max(0, 1 - dragOffset.value / Math.max(1, previewDialog.value?.offsetHeight ?? 1))
  }
  function endPreviewDrag(event: PointerEvent) {
    if (dragPointer !== event.pointerId) return
    const shouldClose = event.type === 'pointerup' && dragOffset.value >= 90
    if (shouldClose) closePreview()
    else resetPreviewDrag()
  }
  const previewAvailable = computed(() => !mobile.value || previewOpen.value)
  let viewportQuery: MediaQueryList | undefined
  let previewOrigin: HTMLElement | null = null
  function updateViewport() {
    mobile.value = viewportQuery?.matches ?? false
    if (!mobile.value) finishPreviewClose()
  }
  onMounted(() => {
    viewportQuery = window.matchMedia('(max-width: 759px)')
    updateViewport()
    viewportQuery.addEventListener('change', updateViewport)
  })
  onBeforeUnmount(() => {
    viewportQuery?.removeEventListener('change', updateViewport)
    if (closeTimer !== undefined) clearTimeout(closeTimer)
    previewDialog.value?.close()
  })
  function finishPreviewClose() {
    if (closeTimer !== undefined) clearTimeout(closeTimer)
    closeTimer = undefined
    if (previewDialog.value?.open) previewDialog.value.close()
    previewOpen.value = false
    previewClosing.value = false
    resetPreviewDrag()
  }
  function closePreview() {
    const dialog = previewDialog.value
    if (previewClosing.value) return
    if (!dialog?.open || !mobile.value || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      finishPreviewClose()
      return
    }
    dragPointer = null
    dragging.value = false
    hasDragged.value = true
    previewClosing.value = true
    // Keep the current drag position until the exit transition moves it offscreen.
    dragOffset.value = Math.max(dragOffset.value, dialog.offsetHeight + 24)
    backdropOpacity.value = 0
    closeTimer = setTimeout(finishPreviewClose, 350)
  }
  function previewTransitionEnd(event: TransitionEvent) {
    if (event.target === previewDialog.value && event.propertyName === 'translate' && previewClosing.value) finishPreviewClose()
  }
  function previewClosed() {
    if (previewDialog.value?.open) return
    finishPreviewClose()
    if (mobile.value && previewOrigin?.isConnected) previewOrigin.focus({ preventScroll: true })
    previewOrigin = null
  }
  async function openPreview(event?: MouseEvent) {
    if (!mobile.value) {
      await nextTick()
      previewPanel.value?.scrollIntoView({ block: 'start' })
      return
    }
    if (previewDialog.value?.open) return
    // Safari doesn't focus a button when it is clicked.
    const origin = event?.currentTarget ?? document.activeElement
    previewOrigin = origin instanceof HTMLElement ? origin : null
    hasDragged.value = false
    previewOpen.value = true
    await nextTick()
    if (mobile.value && previewOpen.value && previewDialog.value && !previewDialog.value.open) previewDialog.value.showModal()
  }
  // Before reaching the sticky inset, the grid can sit much lower in the
  // viewport. Reserve that space as well so the entire panel fits on screen.
  watch([previewPanel, mobile], ([panel, isMobile], _, onCleanup) => {
    if (!import.meta.client || !panel || isMobile) return
    const grid = panel.closest<HTMLElement>('.constructor-grid')
    const shell = grid?.parentElement
    if (!grid || !shell) return
    let frame = 0
    let lastTop: number | undefined
    function update() {
      frame = 0
      // Measure the grid without the animated offset. CSS adds it back in sync with the sticky inset.
      const shift = parseFloat(getComputedStyle(shell!).insetBlockStart) || 0
      const top = Math.ceil(grid!.getBoundingClientRect().top - shift)
      if (top !== lastTop) {
        lastTop = top
        panel!.style.setProperty('--preview-grid-top', top + 'px')
      }
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(update)
    }
    const observer = 'ResizeObserver' in window ? new ResizeObserver(schedule) : undefined
    observer?.observe(grid)
    observer?.observe(shell)
    window.addEventListener('scroll', schedule, { passive: true })
    window.addEventListener('resize', schedule)
    update()
    onCleanup(() => {
      cancelAnimationFrame(frame)
      observer?.disconnect()
      window.removeEventListener('scroll', schedule)
      window.removeEventListener('resize', schedule)
      panel.style.removeProperty('--preview-grid-top')
    })
  }, { immediate: true, flush: 'post' })

  return {
    mobile,
    previewOpen,
    previewAvailable,
    dragOffset,
    dragging,
    hasDragged,
    previewClosing,
    backdropOpacity,
    startPreviewDrag,
    movePreviewDrag,
    endPreviewDrag,
    openPreview,
    closePreview,
    previewClosed,
    previewTransitionEnd,
  }
}
