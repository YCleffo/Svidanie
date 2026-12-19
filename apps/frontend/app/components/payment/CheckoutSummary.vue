<script setup lang="ts">
import { paymentAmount } from '#shared/types/payments'

defineProps<{ amount: number, oldAmount?: number | null, mode: string, label?: string }>()
</script>

<template>
  <div class="checkout-summary" aria-live="polite">
    <div class="checkout-summary-label">
      <span>К оплате</span>
      <small v-if="label">{{ label }}</small>
    </div>
    <div class="checkout-summary-amount">
      <s v-if="oldAmount && oldAmount > amount">{{ paymentAmount(oldAmount, mode) }}</s>
      <strong>{{ paymentAmount(amount, mode) }}</strong>
    </div>
  </div>
</template>

<style scoped>
.checkout-summary{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 16px;padding:14px 16px;border:1px solid var(--line);border-radius:var(--ui-control-radius);background:var(--page);min-width:0}
.checkout-summary-label,.checkout-summary-amount{display:grid;gap:2px;min-width:0;overflow-wrap:anywhere}
.checkout-summary-label span{font-weight:750}
.checkout-summary-label small,.checkout-summary-amount s{color:var(--muted);font-size:.875rem}
.checkout-summary-amount{margin-inline-start:auto;text-align:end}
.checkout-summary-amount strong{font-size:clamp(1.2rem,4vw,1.5rem);line-height:1.2;font-variant-numeric:tabular-nums}
</style>
