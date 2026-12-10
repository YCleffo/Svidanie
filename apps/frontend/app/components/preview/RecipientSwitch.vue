<script setup lang="ts">
import { Heart, Sparkle } from '@lucide/vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'

const model = defineModel<'her' | 'him'>({ required: true })
defineProps<{ block?: boolean }>()
const options = [
  { value: 'her' as const, label: 'Для неё', icon: Heart },
  { value: 'him' as const, label: 'Для него', icon: Sparkle },
]
</script>

<template>
  <BaseSegmented v-model="model" :options="options" label="Для кого открытка?" class="recipient-switch" :data-audience="model" :block="block" recipient />
</template>
