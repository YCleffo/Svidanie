<script setup lang="ts">
import { LockKeyhole, Send, CreditCard, ShieldCheck, ArrowRight, Building2, Palette, FileText, ShoppingBag } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'

definePageMeta({ layout: false })
useHead({ title: 'Первоначальная настройка', meta: [{ name: 'robots', content: 'noindex, nofollow, noarchive' }] })
const steps = [
  { title: 'Реквизиты исполнителя', description: 'Заполните сведения, которые увидят посетители.', icon: Building2 },
  { title: 'Брендинг', description: 'Проверьте название и оформление сайта.', icon: Palette },
  { title: 'Telegram', description: 'Подключите бота и проверьте его работу.', icon: Send },
  { title: 'Тарифы и услуги', description: 'Проверьте цены публикации, правок и продлений.', icon: ShoppingBag },
  { title: 'Документы', description: 'Утвердите и опубликуйте четыре редакции. После этого готовый сайт можно открыть без оплаты.', icon: FileText },
  { title: 'ЮKassa', description: 'Подключите магазин для приёма платежей.', icon: CreditCard },
  { title: 'Коммерческие платежи', description: 'После проверки отдельно подтвердите готовность расчётов.', icon: ShieldCheck },
]
</script>

<template>
  <main class="site-shell installation-screen">
    <section class="editor-panel editor-content installation-card">
      <div class="brand brand-centered"><img src="/brand/Lovrenta-transparent.svg" alt="Lovrenta" width="104" height="104" class="brand-icon"></div>
      <div class="installation-heading">
        <h1>Настроим ваш сервис</h1>
        <p>Lovrenta пока закрыта для посетителей. Для начала работы необходимо завершить первоначальную настройку.</p>
      </div>
      <div class="installation-steps">
        <div v-for="(step, index) in steps" :key="step.title" class="installation-step">
          <div class="installation-icon"><component :is="step.icon" :size="21" aria-hidden="true" /></div>
          <div><strong>{{ index + 1 }}. {{ step.title }}</strong><p>{{ step.description }}</p></div>
          <LockKeyhole :size="16" class="installation-lock" aria-hidden="true" />
        </div>
      </div>
      <BaseButton block @click="navigateTo('/admin/login')">Начать настройку <ArrowRight :size="18" aria-hidden="true" /></BaseButton>
      <p class="installation-note"><ShieldCheck :size="16" aria-hidden="true" /> Только для администратора сервиса</p>
    </section>
  </main>
</template>

<style scoped>
.installation-screen { min-height: 100dvh; display: grid; place-items: center; padding-block: 24px; }
.installation-card { width: min(100%, 520px); padding: clamp(20px, 5vw, 36px); gap: 24px; }
.installation-heading { text-align: center; display: grid; gap: 10px; }
.installation-heading h1 { margin: 0; font-size: clamp(1.7rem, 5vw, 2.2rem); line-height: 1.15; }
.installation-heading p, .installation-step p, .installation-note { margin: 0; color: var(--muted); line-height: 1.5; font-size: .9rem; }
.installation-steps { display: grid; }
.installation-step { display: grid; grid-template-columns: 44px minmax(0, 1fr) 16px; align-items: center; gap: 12px; padding-block: 13px; border-bottom: 1px solid var(--line); }
.installation-step:last-child { border-bottom: 0; }
.installation-step p { margin-top: 3px; }
.installation-icon { height: 44px; display: grid; place-items: center; background: var(--page); border-radius: var(--ui-control-radius); color: var(--brand-ink); }
.installation-lock { color: var(--muted); }
.installation-note { display: flex; align-items: center; justify-content: center; gap: 6px; }
.installation-note svg { flex-shrink: 0; }
</style>
