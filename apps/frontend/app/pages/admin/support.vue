<script setup lang="ts">
import SupportDesk from '~/components/support/SupportDesk.vue'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Обращения в поддержку' })
</script>
<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Поддержка</h1><p>Очередь обращений, переписка, назначения и вложения.</p></div>
    <SupportDesk operator />
  </main>
</template>
