<script setup lang="ts">
import { ArrowLeft } from '@lucide/vue'
import { motion, useReducedMotion } from 'motion-v'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseLoader from '~/components/ui/BaseLoader.vue'
import MediaPicker from '~/components/ui/MediaPicker.vue'
import LocalMediaPreview from '~/components/preview/LocalMediaPreview.vue'

const enabled = ref(true)
const reducedMotion = useReducedMotion()
const text = ref('')
const dialog = ref(false)
const notice = ref(false)
const color = ref('#a43b54')
const { media, error, select, clear } = useLocalMedia()
useHead({ meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
</script>

<template>
  <div>
    <SiteHeader />
    <main class="site-shell constructor-shell">
      <NuxtLink to="/" class="back-link"><ArrowLeft :size="17" aria-hidden="true" /> На главную</NuxtLink>
      <div class="section-heading"><p class="eyebrow">Внутренний каталог</p><h1>Дизайн-система</h1><p>Компоненты, состояния и интерактивные примеры. Не продуктовая страница.</p></div>
      <div class="ui-catalog">
        <section class="editor-panel editor-content" :style="{ '--brand-primary': color }">
          <h2>Управление</h2>
          <div class="catalog-actions"><BaseButton @click="notice = true">Показать уведомление</BaseButton><BaseButton variant="secondary" @click="dialog = true">Открыть окно</BaseButton><BaseButton disabled>Недоступно</BaseButton></div>
          <BaseField v-model="text" label="Текстовое поле" />
          <BaseSwitch v-model="enabled" label="Анимация" description="Пример переключателя" />
          <label class="color-field">Акцент <input v-model="color" type="color" aria-label="Цвет акцента"></label>
          <BaseNotice v-if="notice" kind="success" dismissible @dismiss="notice = false">Настройки применены к примеру.</BaseNotice>
          <BaseNotice kind="info">Всё работает локально, без сохранения данных.</BaseNotice>
          <BaseLoader />
          <motion.div class="motion-sample" :initial="false" :animate="{ x: enabled && !reducedMotion ? 55 : 0, scale: enabled && !reducedMotion ? 0.9 : 1 }" :transition="{ duration: reducedMotion ? 0 : 0.35 }" aria-hidden="true" />
        </section>
        <section class="editor-panel editor-content">
          <h2>Мультимедиа</h2>
          <MediaPicker :media="media" :error="error" @select="select" @clear="clear" />
          <LocalMediaPreview v-if="media" :media="media" />
        </section>
      </div>
      <BaseDialog v-model="dialog" title="Пример диалога"><p>Диалог закрывается по Escape или кнопке.</p><BaseButton @click="dialog = false">Понятно</BaseButton></BaseDialog>
    </main>
  </div>
</template>
