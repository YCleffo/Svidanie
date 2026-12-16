<script setup lang="ts">
import { X } from '@lucide/vue'

const open = defineModel<boolean>({ required: true })
withDefaults(defineProps<{ title: string, size?: 'default' | 'wide', closeDisabled?: boolean }>(), { size: 'default', closeDisabled: false })
const id = useId()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')
let previousFocus: HTMLElement | null = null
let previousScroll: { left: number, top: number } | null = null
let restoreFrame: number | undefined

function restorePosition(position = previousScroll) {
  if (position) window.scrollTo({ ...position, behavior: 'instant' })
}
function restoreAfterLayout(position: { left: number, top: number } | null) {
  if (restoreFrame !== undefined) cancelAnimationFrame(restoreFrame)
  if (!position) return
  restoreFrame = requestAnimationFrame(() => {
    restoreFrame = undefined
    restorePosition(position)
  })
}

function sync(value: boolean) {
  const element = dialog.value
  if (!element) return
  if (value && !element.open) {
    previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    previousScroll = { left: window.scrollX, top: window.scrollY }
    element.showModal()
    restorePosition()
  } else if (!value && element.open) {
    element.close()
    restorePosition()
  }
}

function closed() {
  const position = previousScroll
  open.value = false
  if (previousFocus?.isConnected) previousFocus.focus({ preventScroll: true })
  restorePosition(position)
  restoreAfterLayout(position)
  previousFocus = null
  previousScroll = null
}

watch(open, sync, { flush: 'post' })
onMounted(() => sync(open.value))
onBeforeUnmount(() => { if (restoreFrame !== undefined) cancelAnimationFrame(restoreFrame); restoreFrame = undefined; previousFocus = null; previousScroll = null; if (dialog.value?.open) dialog.value.close() })
</script>

<template>
  <dialog ref="dialog" class="ui-dialog" :class="{ 'ui-dialog--wide': size === 'wide' }" :aria-labelledby="id" @close="closed" @cancel.prevent="!closeDisabled && (open = false)">
    <div class="dialog-heading"><h2 :id="id">{{ title }}</h2><button type="button" class="icon-button" aria-label="Закрыть" title="Закрыть" :disabled="closeDisabled" @click="open = false"><X :size="20" aria-hidden="true" /></button></div>
    <div class="dialog-body"><slot /></div>
    <div v-if="$slots.footer" class="dialog-footer"><slot name="footer" /></div>
  </dialog>
</template>
