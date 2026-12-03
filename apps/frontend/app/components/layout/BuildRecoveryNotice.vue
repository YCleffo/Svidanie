<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
const recovery = useState<'update' | 'chunk' | null>('build-recovery', () => null)
function refresh() {
  // The constructor has its own beforeunload guard. Other pages may contain
  // unsaved forms, so ask before reloading there.
  if (window.location.pathname !== '/constructor' && !window.confirm('Обновить страницу? Несохранённые изменения будут потеряны.')) return
  window.location.reload()
}
</script>

<template>
  <div v-if="recovery" class="build-recovery" role="region" aria-label="Обновление приложения">
    <BaseNotice :kind="recovery === 'chunk' ? 'error' : 'info'" dismissible @dismiss="recovery = null">
      <strong>{{ recovery === 'chunk' ? 'Не удалось загрузить часть приложения' : 'Доступна новая версия' }}</strong>
      <p>Обновите страницу, когда будете готовы. Перед обновлением сохраните изменения; локальные файлы и PIN могут потребовать повторного ввода.</p>
      <BaseButton variant="secondary" block @click="refresh">Обновить страницу</BaseButton>
    </BaseNotice>
  </div>
</template>

<style scoped>
.build-recovery{position:fixed;z-index:70;top:max(8px,env(safe-area-inset-top,0px));left:50%;translate:-50% 0;width:min(480px,calc(100% - 24px));max-height:calc(100dvh - 16px);overflow:auto;border-radius:var(--ui-control-radius);background:var(--surface);box-shadow:0 8px 32px #30252a26}
.build-recovery :deep(.notice-copy){display:grid;gap:8px;min-width:0}
.build-recovery p{margin:0}
</style>
