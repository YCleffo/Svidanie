<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import SupportDesk from '~/components/support/SupportDesk.vue'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Обращения в поддержку' })
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Поддержка" description="Очередь обращений, переписка, назначения и вложения." />
    <SupportDesk operator />
  </main>
</template>
