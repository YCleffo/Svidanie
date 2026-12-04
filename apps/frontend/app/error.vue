<script setup lang="ts">
import type { NuxtError } from '#app'
import BaseButton from '~/components/ui/BaseButton.vue'
const props = defineProps<{ error: NuxtError }>()
const notFound = computed(() => props.error.statusCode === 404)
const { displayName } = useBranding()
useHead({ title: displayName, meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
function refresh() { window.location.reload() }
function home() { void clearError({ redirect: '/' }) }
</script>

<template>
  <main class="site-shell auth-shell">
    <section class="editor-panel editor-content" aria-labelledby="error-heading">
      <p class="eyebrow">{{ displayName }}</p>
      <h1 id="error-heading" class="auth-title">{{ notFound ? 'Страница не найдена' : 'Не удалось открыть страницу' }}</h1>
      <p>{{ notFound ? 'Проверьте ссылку или вернитесь на главную.' : 'Проверьте соединение и попробуйте обновить страницу. Если вы редактировали открытку, черновик можно восстановить в той же вкладке при доступном автосохранении.' }}</p>
      <BaseButton v-if="!notFound" block @click="refresh">Обновить страницу</BaseButton>
      <BaseButton variant="secondary" block @click="home">На главную</BaseButton>
    </section>
  </main>
</template>
