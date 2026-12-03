<script setup lang="ts">
import { X } from '@lucide/vue'

const open = defineModel<boolean>({ required: true })
defineProps<{ title: string }>()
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
  <dialog ref="dialog" class="ui-dialog" :aria-labelledby="id" @close="closed" @cancel.prevent="open = false">
    <div class="dialog-heading"><h2 :id="id">{{ title }}</h2><button type="button" class="icon-button" aria-label="Закрыть" @click="open = false"><X :size="20" aria-hidden="true" /></button></div>
    <div class="dialog-body"><slot /></div>
  </dialog>
</template>
