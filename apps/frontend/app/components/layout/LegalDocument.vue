<script setup lang="ts">
import LegalArticle from './LegalArticle.vue'
import SiteHeader from './SiteHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import type { LegalSlug, PublicLegalRevision } from '#shared/types/legal'

const props = defineProps<{ kind: LegalSlug }>()
const route = useRoute()
const revision = computed(() => typeof route.query.revision === 'string' ? route.query.revision : undefined)
const { data: document, error, pending, refresh } = await useFetch<PublicLegalRevision>(() => '/internal/legal/' + props.kind, { query: { revision } })
useHead(() => ({ title: document.value?.title ?? 'Юридический документ' }))
const opened = useState('cookie-settings-open', () => false)
</script>

<template>
  <div class="legal-page">
    <SiteHeader minimal />
    <main class="site-shell legal-document">
      <NuxtLink to="/" class="legal-back">← На главную</NuxtLink>
      <p v-if="pending" role="status">Загрузка документа…</p>
      <div v-else-if="error || !document" role="alert">
        <h1>Документ недоступен</h1>
        <p>Не удалось получить опубликованную редакцию.</p>
        <BaseButton variant="secondary" @click="refresh()">Повторить</BaseButton>
      </div>
      <template v-else>
        <LegalArticle :document="document" />
        <div class="legal-actions">
          <BaseButton v-if="kind === 'cookies'" variant="secondary" @click="opened = true">Изменить настройки cookies</BaseButton>
          <NuxtLink v-if="revision" :to="'/' + kind">Текущая редакция</NuxtLink>
          <NuxtLink v-else :to="{ path: '/' + kind, query: { revision: document.id } }">Ссылка на эту редакцию</NuxtLink>
        </div>
      </template>
    </main>
  </div>
</template>

<style scoped>
.legal-page{background:var(--page);min-height:100vh}
.legal-document{max-width:760px;padding-block:30px 45px}
.legal-back,.legal-actions a{color:var(--brand-ink);text-decoration:underline}
.legal-actions{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin-top:24px}
</style>
