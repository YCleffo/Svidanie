<script setup lang="ts">
import { ArrowRight, Heart, Gift, Flower2, Sparkles, PenLine, Send, ChevronDown, Snowflake } from '@lucide/vue'
import CustomerReviews from '~/components/preview/CustomerReviews.vue'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import LegalFooter from '~/components/layout/LegalFooter.vue'
import DecorativeBackground from '~/components/preview/DecorativeBackground.vue'
import MotionToggle from '~/components/preview/MotionToggle.vue'
import InvitationCard from '~/components/preview/InvitationCard.vue'
import RecipientSwitch from '~/components/preview/RecipientSwitch.vue'
import OccasionMascot from './OccasionMascot.vue'
import OccasionDemo from './OccasionDemo.vue'
import { occasionContent } from '#shared/utils/occasion-landing'
import { occasionKind, occasionPalette, preferredTheme, occasionForAudience, categoryVisible } from '#shared/utils/occasion-palette'
import type { PublicHomeFaq } from '#shared/types/home-faq'

const route = useRoute()
const occasion: Record<string, string> = { '/date': 'meeting', '/meeting': 'meeting', '/birthday': 'birthday', '/dr': 'birthday', '/march-8': 'spring', '/8marta': 'spring', '/february-23': 'february-23', '/valentine': 'valentine', '/new-year': 'new-year' }
const icons = { heart: Heart, gift: Gift, flower: Flower2 }
const { categories, templates, draft, selectCategory, selected } = await useCatalog()
function occasionAt(path: string) { return occasion[path.replace(/\/+$/, '') || '/'] }
const initialOccasion = occasionAt(route.path)
if (initialOccasion) selectCategory(initialOccasion)
const audience = ref<'her' | 'him'>(route.path === '/february-23' ? 'him' : 'her')
function categoriesFor(recipient: 'her' | 'him') {
  return categories.value.filter(item => categoryVisible(item.id, recipient))
}
const visibleCategories = computed(() => categoriesFor(audience.value))
const categoryVariants = computed(() => (['her', 'him'] as const).map(categoriesFor))
const cardCopyVariants = computed(() => categories.value.flatMap(category => {
  const template = templates.value.find(item => item.category_id === category.id)
  return template ? [{ title: template.content.title, message: template.content.message }] : []
}))
const mood = computed(() => occasionKind(draft.category, draft.icon))
const palette = computed(() => occasionPalette(mood.value, audience.value))
// The viewport scrollbar belongs to html, outside the themed page.
useHead(() => ({ htmlAttrs: { style: { '--page-scrollbar-accent': palette.value['--occasion-accent'] } } }))
const pageBackground = computed(() => ({
  ...draft.background,
  effect: mood.value === 'date' && draft.background.effect === 'snow' ? 'hearts' as const : draft.background.effect,
  palette: mood.value === 'winter' || (mood.value === 'date' && audience.value === 'him') ? 'cool' as const : draft.background.palette,
}))
const cookie = useCookie<'essential' | 'preferences' | null>('loventra_cookie_choice_v1')
const paused = useState('ambient-disabled', () => false)
function applyAudience() {
  const category = occasionForAudience(draft.category, audience.value)
  if (category !== draft.category) selectCategory(category)
  const themes = selected.value?.content.themes ?? []

  const theme = preferredTheme(mood.value, audience.value, themes)
  if (theme) draft.theme = theme
}
onMounted(() => {
  if (cookie.value === 'preferences') {
    try { if (!['/march-8','/8marta','/february-23'].includes(route.path) && localStorage.getItem('loventra-recipient-preference') === 'him') audience.value = 'him' } catch { /* optional */ }
  }
  applyAudience()
})
watch(audience, () => {
  applyAudience()
  if (cookie.value === 'preferences') {
    try { localStorage.setItem('loventra-recipient-preference', audience.value) } catch { /* optional */ }
  }
})
function chooseCategory(id: string) { selectCategory(occasionForAudience(id, audience.value)); applyAudience() }
watch(() => route.path, path => { if (path === '/february-23') audience.value = 'him'; if (['/march-8','/8marta'].includes(path)) audience.value = 'her'; const selectedOccasion = occasionAt(path); if (selectedOccasion) chooseCategory(selectedOccasion) })
const target = computed(() => ({ path: '/constructor', query: { recipient: audience.value, category: draft.category, template: draft.templateId } }))
const headings = { date: 'на свидание', birthday: 'с днём рождения', spring: 'с 8 Марта', winter: 'на Новый год', defender: 'с 23 Февраля', valentine: 'с Днём святого Валентина' }
const heading = computed(() => headings[mood.value])
const allHeadings = Object.values(headings)
const allVisuals = Object.values(occasionContent)
const visual = computed(() => occasionContent[['winter','defender','valentine'].includes(mood.value) ? mood.value as 'winter' | 'defender' | 'valentine' : draft.icon])
const stepIcons = [Sparkles, PenLine, Gift, Send]
const steps = computed(() => visual.value.steps.map((step, index) => ({ ...step, number: String(index + 1).padStart(2, '0'), icon: stepIcons[visual.value.steps.length === 3 && index === 2 ? 3 : index] })))
const { data: homeFaq } = await useAsyncData('public-home-faq', async () => {
  try { return await $fetch<PublicHomeFaq>('/internal/home-faq', { timeout: 3000 }) } catch { return null }
}, { default: () => null })
const builtinQuestions = computed(() => [
  { q: 'Как работает онлайн-открытка?', a: 'Выбираешь оформление, добавляешь имя, текст и вложения, сохраняешь открытку. После подтверждённой оплаты получаешь ссылку для отправки.' },
  { q: 'Нужна ли регистрация?', a: 'Предпросмотр доступен без входа. Для сохранения и публикации нужен личный кабинет с авторизацией через Telegram.' },
  { q: 'Можно ли добавить свои фото и музыку?', a: 'Да, если медиавложения включены в настройках сервиса. Можно добавить до пяти поддерживаемых файлов в сохранённую открытку.' },
  ...visual.value.questions,
  { q: 'Сколько стоит открытка и как долго работает ссылка?', a: 'Создание и предпросмотр бесплатны. Актуальная стоимость публикации и срок действия ссылки будут показаны на финальном шаге конструктора.' },
  { q: 'Можно ли закрыть открытку от посторонних?', a: 'Можно установить PIN-код, выбрать время открытия или отозвать опубликованную ссылку в кабинете.' },
  { q: 'Как обратиться за помощью или возвратом?', a: 'Условия обращения описаны в разделе публичной оферты. Контакты исполнителя должны быть заполнены перед коммерческим запуском.' },
])
// Admin-managed items replace the built-in set; an unavailable or empty API keeps the fallback.
const questions = computed(() => {
  const items = homeFaq.value?.items ?? []
  if (items.length) return items.map(item => ({ key: item.id, q: item.question, a: item.answer }))
  return builtinQuestions.value.map((item, index) => ({ key: 'builtin-' + index, q: item.q, a: item.a }))
})
const openQuestion = ref<number | null>(null)
watch(mood, () => { openQuestion.value = null })
</script>
<template>
  <div class="ambient-page landing-page" :data-motion-paused="paused" :data-occasion="draft.icon" :data-mood="mood" :data-audience="audience" :style="palette">
    <DecorativeBackground :config="pageBackground" page />
    <SiteHeader minimal />
    <main class="site-shell">
      <section class="landing-hero grid items-center">
        <div class="landing-copy flex flex-col items-center text-center">
          <div class="landing-title-slot">
            <div v-for="item in allHeadings" :key="item" class="landing-title-measure" aria-hidden="true" inert>Онлайн-открытка <em>{{ item }}</em></div>
            <h1 class="landing-title">Онлайн-открытка <em>{{ heading }}</em></h1>
          </div>
          <RecipientSwitch v-model="audience" />
          <div class="landing-lead-slot">
            <span v-for="item in allVisuals" :key="item.lead" class="landing-lead-measure" aria-hidden="true" inert>{{ item.lead }}</span>
            <p class="landing-lead">{{ visual.lead }}</p>
          </div>
          <div class="landing-cta-wrap" data-magnetic-group data-magnetic>
            <div class="landing-cta-motion" data-magnetic-motion>
            <OccasionMascot :kind="mood" :audience="audience" class="cta-mascot" />
            <NuxtLink :to="target" class="ui-button ui-button--primary landing-action">Попробовать конструктор <ArrowRight :size="20" aria-hidden="true" /></NuxtLink>
            </div>
          </div>
          <p class="landing-caption">Создание и предпросмотр — бесплатно.</p>
        </div>
        <div class="landing-preview flex flex-col items-center">
          <div class="landing-card-host w-full" data-magnetic data-magnetic-group>
          <div class="landing-card-wrap w-full" data-magnetic-motion>
            <InvitationCard v-if="selected" :draft="draft" :copy-variants="cardCopyVariants" />
            <span class="preview-sparkle sparkle-one" aria-hidden="true">✦</span><span class="preview-sparkle sparkle-two" aria-hidden="true">♡</span>
          </div>
          </div>
          <div class="landing-preview-controls flex w-full justify-end"><MotionToggle /></div>
        </div>
      </section>
      <section class="landing-section landing-how" aria-labelledby="how-title">
        <div class="landing-stable-slot">
          <div v-for="item in allVisuals" :key="item.eyebrow" class="landing-section-heading landing-measure" aria-hidden="true" inert><div class="landing-section-title">Как это работает <em>{{ item.steps.length }} простых шага</em></div><p>{{ item.how }}</p></div>
          <div class="landing-section-heading"><h2 id="how-title" class="landing-section-title">Как это работает <em>{{ steps.length }} простых шага</em></h2><p>{{ visual.how }}</p></div>
        </div>
        <div class="landing-stable-slot">
          <div v-for="item in allVisuals" :key="item.eyebrow" class="landing-measure grid gap-8 sm:grid-cols-2" :class="item.steps.length === 3 ? 'md:grid-cols-3' : 'lg:grid-cols-4'" aria-hidden="true" inert>
            <div v-for="(step, index) in item.steps" :key="index" class="landing-step"><div class="step-art"><span>{{ step.art }}</span></div><div class="landing-step-title">{{ step.title }}</div><p>{{ step.text }}</p></div>
          </div>
          <div class="grid gap-8 sm:grid-cols-2" :class="steps.length === 3 ? 'md:grid-cols-3' : 'lg:grid-cols-4'">
            <article v-for="step in steps" :key="step.number" class="landing-step">
              <div class="step-art"><span aria-hidden="true">{{ step.art }}</span><component :is="step.icon" :size="23" aria-hidden="true" /><small>{{ step.number }}</small></div>
              <h3 class="landing-step-title">{{ step.title }}</h3><p>{{ step.text }}</p>
            </article>
          </div>
        </div>
      </section>
      <section class="landing-section" aria-labelledby="categories-title">
        <div class="landing-section-heading"><h2 id="categories-title">Для любого <em>повода</em></h2><p>Выбери настроение — послание будет твоим.</p></div>
        <div class="landing-stable-slot">
          <div v-for="(items, index) in categoryVariants" :key="index" class="landing-category-grid landing-measure grid gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-hidden="true" inert>
            <div v-for="item in items" :key="item.id" class="landing-category-measure"><span class="landing-category-icon" /><strong>{{ item.label }}</strong><span>{{ item.description }}</span></div>
          </div>
          <div class="landing-category-grid grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <button v-for="item in visibleCategories" :key="item.id" type="button" class="landing-category" :aria-pressed="draft.category === item.id" @click="chooseCategory(item.id)">
              <span class="landing-category-icon"><component :is="item.id === 'new-year' ? Snowflake : icons[item.icon]" :size="26" aria-hidden="true" /></span><strong>{{ item.label }}</strong><span>{{ item.description }}</span>
            </button>
          </div>
        </div>
        <div id="checkout" class="landing-publication"><NuxtLink :to="target" class="landing-secondary-link">Создать открытку <ArrowRight :size="16" aria-hidden="true" /></NuxtLink></div>
      </section>
      <OccasionDemo v-if="!['winter','defender','valentine'].includes(mood)" :kind="draft.icon" />
      <section class="landing-section faq-section" aria-labelledby="faq-title">
        <div class="landing-section-heading"><h2 id="faq-title">Частые <em>вопросы</em></h2><p>Всё, что хочется узнать перед отправкой.</p></div>
        <div class="faq-list">
          <article v-for="(item,index) in questions" :key="item.key" class="faq-item" :data-open="openQuestion === index" data-magnetic data-magnetic-group>
            <div class="faq-motion" data-magnetic-motion>
            <h3><button type="button" data-magnetic-anchor :aria-expanded="openQuestion === index" :aria-controls="'faq-answer-' + index" @click="openQuestion = openQuestion === index ? null : index">{{ item.q }}<ChevronDown :size="20" aria-hidden="true" /></button></h3>
            <div :id="'faq-answer-' + index" class="faq-answer" :inert="openQuestion !== index"><div><p>{{ item.a }}</p></div></div>
            </div>
          </article>
        </div>
      </section>
      <CustomerReviews />
    </main>
    <LegalFooter :audience="audience" />
  </div>
</template>
<style scoped>
.landing-page { --occasion-accent:#b33268;--occasion-hover:#a8295e;--occasion-soft:#f8dce7;--occasion-surface:#fcfafb;--occasion-ink:#9b4870;background-color:var(--occasion-surface); }
.landing-page[data-occasion=gift]{--occasion-accent:#8052a0;--occasion-hover:#684184;--occasion-soft:#ede1f5;--occasion-surface:#fdf9f5;--occasion-ink:#815c8f}
.landing-page[data-occasion=flower]{--occasion-accent:#43795e;--occasion-hover:#34644c;--occasion-soft:#e3efe3;--occasion-surface:#f7faf4;--occasion-ink:#48765c}
.landing-hero { max-width:1000px;margin:auto;grid-template-columns:minmax(0,1.22fr) minmax(0,.78fr);gap:clamp(28px,5vw,72px);padding:54px 0 76px; }
.landing-copy { grid-column:1;grid-row:1;gap:19px;min-width:0;width:100%; }
.landing-title,.landing-title-measure { font-family:var(--display-font);font-size:clamp(2.25rem,4vw,4rem);font-weight:800;line-height:1.06;letter-spacing:-.04em;text-wrap:balance;overflow-wrap:anywhere;min-width:0;width:100%; }
.landing-title em,.landing-title-measure em,.landing-section-heading em { display:block;font-style:normal;color:var(--occasion-accent); }
.landing-lead,.landing-lead-measure { max-width:39ch;font-size:1.02rem;line-height:1.65;color:#776673;text-wrap:pretty; }
.landing-cta-wrap { position:relative;margin-top:52px;width:min(100%,350px); }
.landing-action { position:relative;isolation:isolate;overflow:hidden;width:100%;min-height:62px;border-radius:999px;background:var(--occasion-accent);font-size:1rem;box-shadow:0 9px 24px color-mix(in srgb,var(--occasion-accent) 18%,transparent);transition:background .2s,box-shadow .2s; }
.landing-action:hover { background:var(--occasion-hover);box-shadow:0 9px 24px color-mix(in srgb,var(--occasion-accent) 15%,transparent); }
.landing-cta-motion { position:relative;width:100%; }
.cta-mascot { position:absolute;width:82px;height:84px;right:15px;top:-66px;z-index:2; }
.landing-caption { color:#81717c;font-size:.78rem; }
.landing-preview { grid-column:2;grid-row:1;width:min(100%,355px);min-width:0;margin:auto; }
.landing-card-host { min-width:0; }
.landing-card-wrap { --preview-inset:8px;--preview-radius:36px;position:relative;padding:var(--preview-inset);border-radius:var(--preview-radius);background:#fff; }
.landing-card-wrap :deep(.invitation-card) { min-height:470px;border-radius:calc(var(--preview-radius) - var(--preview-inset));justify-content:center;padding:34px 20px; }
.landing-card-wrap :deep(.invitation-card h2) {font-family:var(--display-font);font-weight:750}
.landing-card-wrap :deep(.envelope) { animation:envelope-float 4s ease-in-out infinite; }
.preview-sparkle {position:absolute;color:#df7c9b;font-size:1.65rem;pointer-events:none;animation:twinkle 3.2s ease-in-out infinite}
.sparkle-one {top:8%;left:-12px}.sparkle-two{right:-9px;bottom:22%;animation-delay:-1.3s}
.landing-preview-controls { margin-top:12px; }.landing-preview-controls :deep(.ambient-toggle){font-size:.74rem}
.landing-section { padding:52px 0;max-width:960px;margin:auto; }.landing-section-heading {text-align:center;margin-bottom:34px}
.landing-section-heading :is(h2,.landing-section-title) {font-weight:800;font-size:clamp(1.9rem,4vw,2.7rem);line-height:1.12;letter-spacing:-.045em}.landing-section-heading p{margin-top:11px;color:#776673}
.landing-step { text-align:center; }.step-art{position:relative;display:grid;place-items:center;min-height:155px;border-radius:34px;background:#fae8ee;color:var(--occasion-accent);overflow:hidden}
.landing-step:nth-child(2) .step-art{background:#eaf1fb;color:#446b90}.landing-step:nth-child(3) .step-art{background:#f5eadd;color:#a46a37}
.step-art span{font-size:4rem;animation:envelope-float 5s ease-in-out infinite}.landing-step:nth-child(2) .step-art span{animation-delay:-1.7s}.landing-step:nth-child(3) .step-art span{animation-delay:-3s}
.step-art svg{position:absolute;top:15px;left:16px}.step-art small{position:absolute;bottom:12px;right:16px}.landing-step :is(h3,.landing-step-title){font-size:1.13rem;font-weight:750;margin-top:16px}.landing-step p{color:#776673;font-size:.9rem;margin-top:8px;line-height:1.6}
.landing-category,.landing-category-measure {display:grid;justify-items:center;gap:7px;background:#f7f0f3;padding:22px 12px;border-radius:26px;transition:background .2s;color:#725563;}.landing-category[aria-pressed=true]{background:var(--occasion-soft);color:var(--occasion-accent)}.landing-category strong,.landing-category-measure strong{font-weight:750;font-size:1.08rem}.landing-category>span:last-child,.landing-category-measure>span:last-child{font-size:.8rem}.landing-category-icon{display:grid;place-items:center;width:50px;height:50px;color:var(--occasion-accent)}
.landing-publication{text-align:center;margin-top:26px;display:grid;gap:14px;color:#776673;font-size:.86rem}.landing-secondary-link{display:inline-flex;align-items:center;justify-content:center;gap:6px;font-weight:700;color:var(--occasion-accent)}
.faq-list{max-width:740px;margin:auto;display:grid;gap:10px}.faq-motion{background:#fff;border-radius:19px;box-shadow:0 3px 20px #45223908;overflow:hidden}.faq-item button{display:flex;align-items:center;justify-content:space-between;gap:18px;width:100%;padding:18px 20px;text-align:left;font-weight:700}.faq-item svg{flex-shrink:0;color:var(--occasion-accent);transition:transform .25s}.faq-item[data-open=true] svg{transform:rotate(180deg)}.faq-answer{display:grid;grid-template-rows:0fr;transition:grid-template-rows .25s}.faq-answer>div{overflow:hidden}.faq-item[data-open=true] .faq-answer{grid-template-rows:1fr}.faq-answer p{padding:0 20px 18px;line-height:1.65;color:#776673;font-size:.94rem}
.landing-page[data-occasion=gift] .step-art{background:#f3e7f9}
.landing-page[data-occasion=gift] .landing-step:nth-child(2n) .step-art{background:#faebdb}
.landing-page[data-occasion=flower] .step-art{background:#e6f0e2}
.landing-page[data-occasion=flower] .landing-step:nth-child(2n) .step-art{background:#f9e7e8}
.landing-page[data-occasion=flower] .landing-category{background:#eef3e9}
.landing-page[data-occasion=flower] .landing-category[aria-pressed=true]{background:var(--occasion-soft)}
.landing-page[data-occasion=gift] .preview-sparkle{color:#9e76bc}
.landing-page[data-occasion=flower] .preview-sparkle{color:#70987a}
@keyframes envelope-float{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}
@keyframes twinkle{0%,100%{opacity:.35}50%{opacity:1}}
[data-motion-paused=true] .preview-sparkle,[data-motion-paused=true] .step-art span,[data-motion-paused=true] .landing-card-wrap :deep(.envelope){animation-play-state:paused}
@media(max-width:800px){.landing-cta-wrap{margin-top:52px}.landing-hero{grid-template-columns:1fr;gap:34px;padding:40px 0 38px}.landing-copy{grid-column:1;grid-row:1;gap:16px}.landing-preview{grid-column:1;grid-row:2;width:min(100%,330px)}.landing-card-wrap :deep(.invitation-card){min-height:300px;padding:22px 15px}.landing-title,.landing-title-measure{font-size:clamp(2.05rem,7.8vw,3.5rem)}.landing-lead,.landing-lead-measure{max-width:32ch;font-size:.98rem}.landing-section{padding:36px 0}}
@media(prefers-reduced-motion:reduce){.preview-sparkle,.step-art span,.landing-card-wrap :deep(.envelope){animation:none}.landing-card-wrap,.landing-action,.landing-category,.faq-answer,.faq-item svg{transition:none}}
/* Palette is inherited by every landing section, not by saved recipient cards. */
.landing-page{background-color:var(--occasion-surface);transition:background-color .45s ease,color .3s ease}
.landing-page :deep(.brand-name){color:var(--occasion-accent);transition:color .3s ease}
.landing-lead,.landing-caption,.landing-section-heading p,.landing-step p,.landing-publication,.faq-answer p{color:var(--occasion-ink)}
.landing-page .landing-category{background:color-mix(in srgb,var(--occasion-soft) 45%,white);color:var(--occasion-ink)}
.landing-page .landing-category[aria-pressed=true]{background:var(--occasion-soft);color:var(--occasion-accent)}
.landing-page .step-art,.landing-page .landing-step:nth-child(n) .step-art{background:var(--occasion-soft);color:var(--occasion-accent)}
.landing-page .landing-step:nth-child(2n) .step-art{background:color-mix(in srgb,var(--occasion-soft) 55%,white)}
.landing-page .preview-sparkle{color:var(--occasion-accent)}
.landing-title em,.landing-title-measure em,.landing-section-heading em,.preview-sparkle,.step-art{transition:color .35s ease,background-color .35s ease}
@media(prefers-reduced-motion:reduce){.landing-page,.landing-title em,.landing-title-measure em,.landing-section-heading em,.preview-sparkle,.step-art,.landing-page :deep(.brand-name){transition:none}}
/* All copy variants share intrinsic grid tracks. Hidden measuring siblings reserve
   the maximum height at the current width/font, without clipping the visible text. */
.landing-title-slot,.landing-lead-slot{display:grid;justify-items:center;align-items:center;width:100%;min-width:0}
.landing-title-slot>*,.landing-lead-slot>*{grid-area:1/1;min-width:0;margin:0}
.landing-title-measure,.landing-lead-measure{visibility:hidden;pointer-events:none;user-select:none}
.landing-title-slot{align-items:end}
.landing-card-wrap :deep(.invitation-card::before){inset:9px;border-radius:calc(var(--preview-radius) - var(--preview-inset) - 9px)}
.landing-card-wrap :deep(.invitation-card h2){min-height:2.36em;display:grid;place-items:center;text-wrap:balance}
.landing-card-wrap :deep(.preview-message){min-height:3em}
@media(max-width:800px){
  .landing-card-wrap{--preview-inset:8px;--preview-radius:36px}
  .landing-card-wrap :deep(.invitation-card){min-height:420px}
}
@media (hover:hover) and (pointer:fine) and (prefers-reduced-motion:no-preference){
  /* Magnetic layers are promoted only while hovered or returning. */
}
.landing-stable-slot{display:grid;min-width:0}
.landing-stable-slot>*{grid-area:1/1;min-width:0}
.landing-stable-slot>.landing-section-heading{align-self:start}
.landing-stable-slot>.grid:not(.landing-category-grid){align-content:start}
.landing-measure{visibility:hidden;pointer-events:none;user-select:none}
.landing-measure .step-art span{animation:none}
.landing-category-grid{grid-auto-rows:1fr}
.landing-category-measure{font:inherit;text-align:center}
</style>
