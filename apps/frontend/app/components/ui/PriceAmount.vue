<script setup lang="ts">
import { paymentAmount } from '#shared/types/payments'

const props = defineProps<{
  amount: number
  oldAmount?: number | null
  mode: string
  strong?: boolean
}>()

const old = computed(() => {
  if (typeof props.oldAmount === 'number' && props.oldAmount > props.amount) return props.oldAmount
  return props.amount > 0 ? props.amount * 2 : null
})
</script>

<template>
  <span class="price-amount">
    <s v-if="old" class="price-old">{{ paymentAmount(old, props.mode) }}</s>
    <strong v-if="props.strong" class="price-current">{{ paymentAmount(props.amount, props.mode) }}</strong>
    <span v-else class="price-current">{{ paymentAmount(props.amount, props.mode) }}</span>
  </span>
</template>

<style scoped>
.price-amount{display:inline-flex;align-items:baseline;gap:5px;white-space:nowrap}
.price-old{color:var(--muted);font-weight:500;text-decoration-thickness:1.5px}
.price-current{font-weight:inherit}
</style>
