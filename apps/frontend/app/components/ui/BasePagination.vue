<script setup lang="ts">
import { ChevronLeft, ChevronRight } from '@lucide/vue'
const props = withDefaults(defineProps<{ total: number, offset: number, limit: number, disabled?: boolean, label?: string }>(), { disabled: false, label: 'Страницы' })
const emit = defineEmits<{ change: [value: { offset: number, limit: number }] }>()
const sizes = [15, 25, 50, 100]
const count = computed(() => Math.max(1, Math.ceil(props.total / props.limit)))
const page = computed(() => Math.min(count.value, Math.floor(props.offset / props.limit) + 1))
const pages = computed(() => {
  if (count.value <= 7) return Array.from({ length: count.value }, (_, i) => i + 1)
  if (page.value <= 4) return [1, 2, 3, 4, 5, 'end', count.value]
  if (page.value >= count.value - 3) return [1, 'start', count.value - 4, count.value - 3, count.value - 2, count.value - 1, count.value]
  return [1, 'start', page.value - 1, page.value, page.value + 1, 'end', count.value]
})
function go(value: number) {
  if (props.disabled || value < 1 || value > count.value || value === page.value) return
  emit('change', { offset: (value - 1) * props.limit, limit: props.limit })
}
function resize(event: Event) {
  const limit = Number((event.target as HTMLSelectElement).value)
  if (!props.disabled && sizes.includes(limit)) emit('change', { offset: 0, limit })
}
</script>
<template>
  <div v-if="total > 15" class="base-pagination">
    <label class="pagination-size">На странице <select class="ui-input" :value="limit" :disabled="disabled" aria-label="Записей на страницу" @change="resize"><option v-for="size in sizes" :key="size" :value="size">{{ size }}</option></select></label>
    <nav v-if="count > 1" class="pagination-pages" :aria-label="label">
      <button type="button" :disabled="disabled || page === 1" aria-label="Предыдущая страница" @click="go(page - 1)"><ChevronLeft :size="17" aria-hidden="true" /></button>
      <template v-for="item in pages" :key="item">
        <button v-if="typeof item === 'number'" type="button" :disabled="disabled" :aria-current="page === item ? 'page' : undefined" :aria-label="'Страница ' + item" @click="go(item)">{{ item }}</button>
        <span v-else aria-hidden="true">…</span>
      </template>
      <button type="button" :disabled="disabled || page === count" aria-label="Следующая страница" @click="go(page + 1)"><ChevronRight :size="17" aria-hidden="true" /></button>
    </nav>
  </div>
</template>
<style scoped>
.base-pagination{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px 12px;min-width:0;font-size:.8rem}
.pagination-size{display:flex;align-items:center;gap:8px;color:var(--muted);white-space:nowrap}
.pagination-size select{width:auto;min-height:36px;padding:5px 9px;font-size:.8rem}
.pagination-pages{display:flex;align-items:center;flex-wrap:wrap;gap:3px;min-width:0}
.pagination-pages button,.pagination-pages span{display:grid;place-items:center;min-width:32px;height:34px;padding:0 5px;border:0;border-radius:8px;background:transparent;color:var(--brand-ink,var(--brand-primary));font-size:.8rem;transition:background-color .18s ease,color .18s ease}
.pagination-pages button[aria-current=page]{background:color-mix(in srgb,var(--brand-primary) 12%,white);font-weight:700}
.pagination-pages button:disabled{opacity:.35;cursor:default}
@media(hover:hover){.pagination-pages button:hover:not(:disabled){background:color-mix(in srgb,var(--brand-primary) 8%,white)}}
@media(prefers-reduced-motion:reduce){.pagination-pages button{transition:none}}
</style>
