<script setup lang="ts">
import { ArrowLeft } from '@lucide/vue'
import { motion, useReducedMotion } from 'motion-v'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseLoader from '~/components/ui/BaseLoader.vue'
import MediaPicker from '~/components/ui/MediaPicker.vue'
import LocalMediaPreview from '~/components/preview/LocalMediaPreview.vue'

const enabled = ref(true)
const reducedMotion = useReducedMotion()
const text = ref('')
const password = ref('')
const loading = ref(false)
const locked = ref(false)
const segment = ref<'first' | 'second' | 'third'>('first')
const segmentOptions = [{ value: 'first' as const, label: 'Первый' }, { value: 'second' as const, label: 'Второй' }, { value: 'third' as const, label: 'Третий' }]
const longDialog = ref(false)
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
          <div class="catalog-actions ui-action-group"><BaseButton @click="notice = true">Показать уведомление</BaseButton><BaseButton variant="secondary" @click="dialog = true">Открыть окно</BaseButton><BaseButton disabled>Недоступно</BaseButton></div>
          <BaseField v-model="text" label="Текстовое поле" placeholder="Введите текст" hint="До 120 символов." :disabled="locked" />
          <BaseField v-model="text" label="Поле с ошибкой" placeholder="Введите значение" error="Пример ошибки валидации." :disabled="locked" />
          <BasePasswordField v-model="password" label="Пароль" autocomplete="new-password" :disabled="locked" />
          <BaseSwitch v-model="locked" label="Заблокировать элементы" />
          <BaseSwitch v-model="loading" label="Состояние загрузки" />
          <BaseButton :loading="loading" :disabled="locked" block>Действие с загрузкой</BaseButton>
          <BaseButton variant="ghost" :disabled="locked" block @click="longDialog = true">Длинное окно</BaseButton>
          <div class="editor-content">
            <h3 class="field-label">Варианты</h3>
            <BaseSegmented v-model="segment" :options="segmentOptions" label="Варианты" :disabled="locked" compact />
          </div>
          <BaseSwitch v-model="enabled" label="Анимация" description="Пример переключателя" :disabled="locked" />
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
      <BaseDialog v-model="longDialog" title="Длинное окно"><p v-for="index in 12" :key="index">Параграф {{ index }}. Заголовок остаётся на месте, содержимое можно прокручивать.</p><BaseButton @click="longDialog = false">Закрыть пример</BaseButton></BaseDialog>
    </main>
  </div>
</template>
