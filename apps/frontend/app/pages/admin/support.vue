<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import SupportDesk from '~/components/support/SupportDesk.vue'
const desk = useTemplateRef<InstanceType<typeof SupportDesk>>('desk')
definePageMeta({ layout: 'admin' })
useHead({ title: 'Обращения в поддержку' })
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Поддержка" :refresh="() => desk?.refresh()" :refreshing="!!desk?.busy" refresh-label="Обновить обращения" />
    <SupportDesk ref="desk" operator />
  </main>
</template>
