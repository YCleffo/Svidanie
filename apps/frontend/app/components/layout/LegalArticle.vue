<script setup lang="ts">
import type { LegalContent } from '#shared/types/legal'

defineProps<{ document: LegalContent }>()
</script>

<template>
  <article class="legal-article">
    <h1>{{ document.title }}</h1>
    <p class="legal-meta">Дата редакции: {{ document.effective_on.split('-').reverse().join('.') }}</p>
    <p v-if="document.legacy" class="legal-warning">В этой редакции часть значений не была сохранена при публикации. Восстановить их по текущим настройкам нельзя.</p>
    <p v-if="document.notice" class="legal-warning">{{ document.notice }}</p>
    <!-- HTML is produced by the backend legal allowlist, including variable escaping. -->
    <!-- eslint-disable-next-line vue/no-v-html -->
    <div class="legal-body" v-html="document.body" />
  </article>
</template>

<style scoped>
.legal-article{min-width:0;line-height:1.75;color:var(--ink);overflow-wrap:anywhere}
.legal-article h1{font-size:clamp(1.65rem,5vw,3rem);line-height:1.15;font-weight:800;letter-spacing:-.035em;margin:18px 0 10px}
.legal-article p,.legal-body :deep(p){margin:8px 0}
.legal-meta{font-size:.85rem;color:var(--muted)}
.legal-article .legal-warning{padding:12px 16px;background:var(--page);border:1px solid var(--line);border-radius:var(--ui-control-radius);margin:16px 0}
.legal-body{overflow-x:auto}
.legal-body :deep(a){color:var(--brand-ink);text-decoration:underline}
.legal-body :deep(h2),.legal-body :deep(h3),.legal-body :deep(h4){font-weight:750;margin:24px 0 8px;scroll-margin-top:16px}
.legal-body :deep(h2){font-size:1.18rem}
.legal-body :deep(ul){list-style:disc;padding-inline-start:1.5rem}
.legal-body :deep(ol){list-style:decimal;padding-inline-start:1.5rem}
.legal-body :deep(table){border-collapse:collapse;width:100%;margin:12px 0}
.legal-body :deep(td),.legal-body :deep(th){border:1px solid var(--line);padding:8px;text-align:left}
.legal-body :deep(blockquote){border-inline-start:3px solid var(--line);padding-inline-start:12px}
</style>
