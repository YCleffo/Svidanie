<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import { defaultLandingVideos, type BrandingView, type LandingVideoKind } from '#shared/types/branding'
const videoKinds: { key: LandingVideoKind, label: string }[] = [{ key: 'meeting', label: 'Свидание' }, { key: 'birthday', label: 'День рождения' }, { key: 'spring', label: '8 Марта' }]

definePageMeta({ layout: 'admin' })
const form = ref<BrandingView | null>(null)
const pending = ref(true)
const saving = ref(false)
const error = ref('')
const saved = ref(false)
useHead({ title: 'Настройки бренда', meta: [{ name: 'robots', content: 'noindex, nofollow' }] })

async function load() {
  pending.value = true
  error.value = ''
  saved.value = false
  try {
    await $fetch('/api/auth/me')
    form.value = await $fetch<BrandingView>('/api/admin/branding')
    form.value.landingVideos ??= defaultLandingVideos()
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
    form.value = await $fetch<BrandingView>('/api/admin/branding', { method: 'PUT', body: form.value })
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
  <main class="admin-page branding-admin">
    <NuxtLink to="/admin" class="back-link">Назад в управление</NuxtLink>
    <div class="section-heading"><h1>Настройки бренда</h1><p>Изменения применяются без пересборки сайта.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="saved" kind="success">Настройки сохранены.</BaseNotice>
    <p v-if="pending" role="status">Загрузка настроек…</p>
    <form v-if="form" class="editor-panel editor-content" @submit.prevent="save">
      <label class="field"><span class="field-label">Название сервиса</span><input v-model="form.name" class="ui-input" maxlength="100" placeholder="Не задано"></label>
      <label class="field"><span class="field-label">Логотип (HTTPS URL или /brand/Lovrenta-transparent.svg)</span><input v-model="form.logoUrl" class="ui-input" type="text" maxlength="500"></label>
      <label class="field"><span class="field-label">Favicon (HTTPS URL или /brand/Lovrenta-transparent.svg)</span><input v-model="form.faviconUrl" class="ui-input" type="text" maxlength="500"></label>
      <label class="color-field">Акцентный цвет <input v-model="form.primaryColor" type="color" aria-label="Акцентный цвет"></label>
      <label class="field"><span class="field-label">SEO-заголовок</span><input v-model="form.seoTitle" class="ui-input" maxlength="120"></label>
      <label class="field"><span class="field-label">Описание</span><textarea v-model="form.description" class="ui-input" maxlength="300" required rows="3" /></label>
      <label class="field"><span class="field-label">Контактный email</span><input v-model="form.contactEmail" class="ui-input" type="email" maxlength="254"></label>
      <label class="field"><span class="field-label">Telegram поддержки (username)</span><input v-model.trim="form.supportTelegram" class="ui-input" maxlength="33" placeholder="@username" pattern="@?[A-Za-z][A-Za-z0-9_]{4,31}"></label>
      <BaseSwitch v-model="form.mediaEnabled" label="Мультимедиа в конструкторе" />
      <section class="editor-content" aria-labelledby="landing-videos-heading">
        <h2 id="landing-videos-heading">Видео на лендинге</h2>
        <p class="demo-note">Укажите прямую HTTPS-ссылку на MP4 или WebM для каждого повода. Пустое поле скрывает блок видео. Изменения вступают в силу после сохранения.</p>
        <div v-for="item in videoKinds" :key="item.key" class="editor-content">
          <label class="field"><span class="field-label">{{ item.label }} — видео</span><input v-model.trim="form.landingVideos[item.key]" class="ui-input" maxlength="1000" placeholder="https://…/video.mp4"></label>
          <div class="catalog-actions">
            <BaseButton variant="secondary" :disabled="saving" @click="form.landingVideos[item.key] = defaultLandingVideos()[item.key]">Стандартное видео</BaseButton>
            <BaseButton variant="secondary" :disabled="saving" @click="form.landingVideos[item.key] = null">Скрыть видео</BaseButton>
          </div>
        </div>
      </section>
      <div class="catalog-actions"><BaseButton type="submit" :disabled="saving">Сохранить</BaseButton><BaseButton variant="secondary" :disabled="saving" @click="load">Обновить настройки</BaseButton></div>
    </form>
    <BaseButton v-else-if="!pending" @click="load">Повторить</BaseButton>
  </main>
</template>
