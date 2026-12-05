<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import { defaultLandingVideos, type BrandingView, type LandingVideoKind } from '#shared/types/branding'
const videoKinds: { key: LandingVideoKind, label: string }[] = [{ key: 'meeting', label: 'Свидание' }, { key: 'birthday', label: 'День рождения' }, { key: 'spring', label: '8 Марта' }]

definePageMeta({ layout: 'admin' })
const form = ref<BrandingView | null>(null)
const defaultVideos = defaultLandingVideos()
const videoSources = ref(defaultLandingVideos())
const videoEnabled = ref<Record<LandingVideoKind, boolean>>({ meeting: true, birthday: true, spring: true })
const pending = ref(true)
const saving = ref(false)
const error = ref('')
const saved = ref(false)
const baseline = ref('')
function snapshot() { return JSON.stringify([form.value, videoSources.value, videoEnabled.value]) }
const canLeave = useUnsavedChanges(() => !!form.value && snapshot() !== baseline.value)
useHead({ title: 'Настройки бренда', meta: [{ name: 'robots', content: 'noindex, nofollow' }] })

function applyBranding(settings: BrandingView) {
  form.value = settings
  const visible = settings.landingVideos ?? defaultVideos
  for (const { key } of videoKinds) {
    const source = visible[key] ?? settings.hiddenLandingVideoSources?.[key]
    videoEnabled.value[key] = visible[key] !== null
    videoSources.value[key] = source === defaultVideos[key] ? '' : source ?? ''
  }
  baseline.value = snapshot()
}

async function load() {
  pending.value = true
  error.value = ''
  saved.value = false
  try {
    await $fetch('/api/auth/me')
    applyBranding(await $fetch<BrandingView>('/api/admin/branding'))
  } catch {
    error.value = 'Не удалось загрузить настройки. Проверьте сессию и повторите.'
  } finally {
    pending.value = false
  }
}
onMounted(load)

async function save() {
  if (!form.value || saving.value) return
  saving.value = true
  error.value = ''
  saved.value = false
  try {
    const landingVideos = defaultLandingVideos()
    const hiddenLandingVideoSources: BrandingView['hiddenLandingVideoSources'] = {}
    for (const { key } of videoKinds) {
      const source = videoSources.value[key]
      landingVideos[key] = videoEnabled.value[key] ? source || defaultVideos[key] : null
      if (!videoEnabled.value[key] && source) hiddenLandingVideoSources[key] = source
    }
    const body = { ...form.value, landingVideos, hiddenLandingVideoSources }
    applyBranding(await $fetch<BrandingView>('/api/admin/branding', { method: 'PUT', body }))
    await refreshNuxtData('public-branding')
    saved.value = true
  } catch {
    error.value = 'Не удалось сохранить. Проверьте поля или обновите настройки при конфликте версий.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Настройки бренда" description="Изменения применяются без пересборки сайта." />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="saved" kind="success">Настройки сохранены.</BaseNotice>
    <p v-if="pending" role="status">Загрузка настроек…</p>
    <form v-if="form" class="editor-panel editor-content" :inert="saving || pending" @submit.prevent="save">
      <label class="field"><span class="field-label">Название сервиса</span><input v-model="form.name" class="ui-input" maxlength="100" placeholder="Не задано"></label>
      <label class="field"><span class="field-label">Логотип (HTTPS URL или /brand/Lovrenta-transparent.svg)</span><input v-model="form.logoUrl" class="ui-input" type="text" maxlength="500" placeholder="https://… или /brand/…"></label>
      <label class="field"><span class="field-label">Favicon (HTTPS URL или /brand/Lovrenta-transparent.svg)</span><input v-model="form.faviconUrl" class="ui-input" type="text" maxlength="500" placeholder="https://… или /brand/…"></label>
      <label class="field"><span class="field-label">SEO-заголовок</span><input v-model="form.seoTitle" class="ui-input" maxlength="120" placeholder="Название страницы в поиске"></label>
      <label class="field"><span class="field-label">Описание</span><textarea v-model="form.description" class="ui-input" maxlength="300" required rows="3" placeholder="Краткое описание сервиса" /></label>
      <label class="field"><span class="field-label">Контактный email</span><input v-model="form.contactEmail" class="ui-input" type="email" maxlength="254" placeholder="name@example.com"></label>
      <label class="field"><span class="field-label">Telegram поддержки (username)</span><input v-model.trim="form.supportTelegram" class="ui-input" maxlength="33" placeholder="@username" pattern="@?[A-Za-z][A-Za-z0-9_]{4,31}"></label>
      <BaseSwitch v-model="form.mediaEnabled" label="Мультимедиа в конструкторе" />
      <section class="editor-content" aria-labelledby="landing-videos-heading">
        <h2 id="landing-videos-heading">Видео на лендинге</h2>
        <p class="demo-note">Оставьте поле пустым для стандартного видео или укажите прямую HTTPS-ссылку на MP4 или WebM. Переключатели вступают в силу после сохранения.</p>
        <div v-for="item in videoKinds" :key="item.key" class="editor-content">
          <BaseSwitch v-model="videoEnabled[item.key]" :label="`${item.label} — показывать видео`" :disabled="saving" />
          <label class="field"><span class="field-label">{{ item.label }} — ссылка на видео</span><input v-model.trim="videoSources[item.key]" class="ui-input" :disabled="saving || !videoEnabled[item.key]" maxlength="1000" placeholder="Стандартное видео"></label>
        </div>
      </section>
      <div class="catalog-actions"><BaseButton type="submit" :disabled="saving">Сохранить</BaseButton><BaseButton icon-only variant="secondary" :disabled="saving || pending" aria-label="Обновить настройки" title="Обновить настройки" @click="canLeave() && load()"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></div>
    </form>
    <BaseButton v-else-if="!pending" @click="load">Повторить</BaseButton>
  </main>
</template>
