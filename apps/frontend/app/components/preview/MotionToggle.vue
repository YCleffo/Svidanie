<script setup lang="ts">
const disabled = useState('ambient-disabled', () => false)
function toggle() {
  disabled.value = !disabled.value
  try { localStorage.setItem('ambient-disabled', disabled.value ? '1' : '0') } catch { /* optional preference */ }
}
</script>
<template>
  <button type="button" class="ambient-toggle" :aria-pressed="disabled" @click="toggle">{{ disabled ? 'Включить эффекты' : 'Отключить эффекты' }}</button>
</template>
