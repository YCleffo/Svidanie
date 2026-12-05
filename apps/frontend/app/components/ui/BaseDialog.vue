<script setup lang="ts">
import { X } from '@lucide/vue'

const open = defineModel<boolean>({ required: true })
withDefaults(defineProps<{ title: string, size?: 'default' | 'wide', closeDisabled?: boolean }>(), { size: 'default', closeDisabled: false })
const id = useId()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')
let previousFocus: HTMLElement | null = null

function sync(value: boolean) {
  const element = dialog.value
  if (!element) return
  if (value && !element.open) {
    previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    element.showModal()
  } else if (!value && element.open) {
    element.close()
  }
}

function closed() {
  open.value = false
  if (previousFocus?.isConnected) previousFocus.focus({ preventScroll: true })
  previousFocus = null
}

watch(open, sync, { flush: 'post' })
onMounted(() => sync(open.value))
onBeforeUnmount(() => { previousFocus = null; if (dialog.value?.open) dialog.value.close() })
</script>

<template>
  <dialog ref="dialog" class="ui-dialog" :class="{ 'ui-dialog--wide': size === 'wide' }" :aria-labelledby="id" @close="closed" @cancel.prevent="!closeDisabled && (open = false)">
    <div class="dialog-heading"><h2 :id="id">{{ title }}</h2><button type="button" class="icon-button" aria-label="Закрыть" title="Закрыть" :disabled="closeDisabled" @click="open = false"><X :size="20" aria-hidden="true" /></button></div>
    <div class="dialog-body"><slot /></div>
    <div v-if="$slots.footer" class="dialog-footer"><slot name="footer" /></div>
  </dialog>
</template>
