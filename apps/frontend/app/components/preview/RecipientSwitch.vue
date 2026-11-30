<script setup lang="ts">
import BaseSegmented from '~/components/ui/BaseSegmented.vue'

const model = defineModel<'her' | 'him'>({ required: true })
const options = [
  { value: 'her' as const, label: 'Для неё', symbol: '♡' },
  { value: 'him' as const, label: 'Для него', symbol: '✦' },
]
</script>

<template>
  <BaseSegmented v-model="model" :options="options" label="Для кого открытка?" class="recipient-switch" :data-audience="model" recipient />
</template>