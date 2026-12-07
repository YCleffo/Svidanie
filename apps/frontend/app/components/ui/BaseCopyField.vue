<script setup lang="ts">
import { Copy, Check } from '@lucide/vue'
const props = defineProps<{ label: string, value: string }>()
const id = useId()
const input = useTemplateRef<HTMLInputElement>('input')
const copied = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
async function copy() {
  try {
    await navigator.clipboard.writeText(props.value)
    copied.value = true
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => { copied.value = false }, 1600)
  } catch { input.value?.focus(); input.value?.select() }
}
watch(() => props.value, () => { copied.value = false; if (timer) clearTimeout(timer) })
onBeforeUnmount(() => { if (timer) clearTimeout(timer) })
</script>

<template>
  <div class="field copy-field">
    <label :for="id" class="field-label">{{ label }}</label>
    <div class="copy-control">
      <input :id="id" ref="input" class="ui-input" :value="value" readonly autocomplete="off" spellcheck="false">
      <button type="button" class="copy-icon" :aria-label="'Скопировать ' + label" :title="copied ? 'Скопировано' : 'Скопировать'" @click="copy"><component :is="copied ? Check : Copy" :size="17" aria-hidden="true" /></button>
    </div>
    <span v-if="copied" class="field-hint" role="status">Скопировано</span>
  </div>
</template>

<style scoped>
.copy-field { min-width: 0; }
.copy-control { position: relative; min-width: 0; }
.copy-control .ui-input { padding-inline-end: 46px; font-family: ui-monospace, monospace; font-size: .85rem; }
.copy-icon { position: absolute; inset-inline-end: 4px; top: 50%; translate: 0 -50%; width: 40px; height: 40px; display: grid; place-items: center; color: var(--muted); border: 0; border-radius: var(--ui-control-radius); background: transparent; cursor: pointer; }
.copy-icon:hover { background: color-mix(in srgb, var(--brand-primary) 7%, transparent); color: var(--brand-primary); }
</style>
