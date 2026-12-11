<script setup lang="ts">
import WinterMascot from './WinterMascot.vue'
import type { Audience, Occasion } from '#shared/utils/occasion-palette'
defineProps<{ kind: Occasion, audience: Audience, still?: boolean }>()
const paused = useState('ambient-disabled', () => false)
</script>
<template>
  <WinterMascot v-if="kind === 'winter'" data-mascot="winter" :data-audience="audience" :still="still" />
  <svg v-else class="occasion-mascot" :data-mascot="kind" :data-paused="paused || still" :data-audience="audience" viewBox="0 0 120 126" fill="none" aria-hidden="true">
    <g v-if="kind === 'date' || kind === 'valentine'">
      <ellipse cx="60" cy="116" rx="40" ry="5" fill="var(--occasion-accent)" opacity=".15"/>
      <path d="M14 57Q14 34 35 34Q49 34 60 49Q71 34 85 34Q106 34 106 57Q106 82 60 113Q14 82 14 57Z" fill="var(--occasion-soft)" stroke="var(--occasion-accent)" stroke-width="2.5"/>
      <path d="M26 54Q29 44 39 44" stroke="#fff" stroke-width="5" stroke-linecap="round"/>
      <circle cx="45" cy="69" r="3" fill="#493d46"/><circle cx="75" cy="69" r="3" fill="#493d46"/>
      <path d="M53 77Q60 84 67 77" stroke="#493d46" stroke-width="2.5" stroke-linecap="round"/>
      <path class="mascot-detail" d="M60 9Q48 0 43 10Q38 21 60 35Q82 21 77 10Q72 0 60 9Z" fill="var(--occasion-accent)" opacity=".8"/>
      <path d="m17 28 3-9m-6 3 9 3m76-9 3 9m-7-3 9-3" stroke="var(--occasion-accent)" stroke-width="2.5" stroke-linecap="round"/>
    </g>
    <g v-else-if="kind === 'defender'">
      <ellipse cx="60" cy="116" rx="39" ry="5" fill="var(--occasion-accent)" opacity=".15"/>
      <path d="M60 8 74 42 111 45 83 70 91 107 60 88 29 107 37 70 9 45 46 42Z" fill="var(--occasion-soft)" stroke="var(--occasion-accent)" stroke-width="3" stroke-linejoin="round"/>
      <circle cx="48" cy="60" r="3" fill="var(--occasion-ink)"/><circle cx="72" cy="60" r="3" fill="var(--occasion-ink)"/>
      <path d="M53 72Q60 79 67 72" stroke="var(--occasion-ink)" stroke-width="2.5" stroke-linecap="round"/>
      <path class="mascot-detail" d="M18 16v14m-7-7h14m77 3v14m-7-7h14" stroke="var(--occasion-accent)" stroke-width="2.5" stroke-linecap="round"/>
    </g>
    <g v-else-if="kind === 'birthday'">
      <ellipse cx="60" cy="116" rx="40" ry="5" fill="#be9b91" opacity=".2"/>
      <path d="M27 69 36 110Q60 120 84 110L93 69Z" fill="#edac86" stroke="#d88f6c" stroke-width="2"/>
      <path d="M43 79 48 109M60 81V111M77 79 72 109" stroke="#fff0da" stroke-width="4" stroke-linecap="round"/>
      <path d="M26 74Q10 64 26 51Q24 36 45 31Q48 17 63 22Q83 22 85 39Q103 47 98 64Q96 81 77 78Q59 89 43 78Q31 84 26 74Z" fill="var(--occasion-soft)" stroke="var(--occasion-accent)" stroke-width="2"/>
      <circle cx="47" cy="57" r="3" fill="#4a3545"/><circle cx="73" cy="57" r="3" fill="#4a3545"/>
      <path d="M53 66Q60 72 67 66" stroke="#4a3545" stroke-width="2.5" stroke-linecap="round"/>
      <path d="M58 30V12" stroke="var(--occasion-accent)" stroke-width="7" stroke-linecap="round"/>
      <path class="mascot-detail" d="M58 0Q48 12 58 15Q68 12 58 0Z" fill="#f1a43d"/>
      <path d="m35 45 5-4m42 6 6 3m-36-14 4 4" stroke="#fff4d9" stroke-width="3" stroke-linecap="round"/>
    </g>
    <g v-else>
      <ellipse cx="60" cy="116" rx="39" ry="5" fill="#95b5a0" opacity=".23"/>
      <path d="M60 108 29 42M60 108 60 30M60 108 93 48" stroke="#529271" stroke-width="5" stroke-linecap="round"/>
      <path d="M49 84Q19 81 17 62Q40 59 49 84ZM72 82Q100 79 104 60Q80 61 72 82Z" fill="#89b89a"/>
      <path d="M15 24Q26 24 30 33Q34 23 45 22L43 41Q39 56 28 54Q16 54 15 40Z" fill="#f1a0b4"/>
      <path d="M45 7Q56 8 60 18Q64 8 76 7L75 32Q72 45 60 45Q48 45 45 32Z" fill="var(--occasion-accent)"/>
      <path class="mascot-detail" d="M80 31Q90 30 94 41Q99 30 109 31L107 49Q103 63 94 62Q83 61 81 48Z" fill="#f3ca76"/>
      <path d="M33 78 87 78 74 113Q60 119 46 113Z" fill="#f6dfcf" stroke="#e8c1aa" stroke-width="2"/>
      <circle cx="51" cy="94" r="2.5" fill="#4a4140"/><circle cx="69" cy="94" r="2.5" fill="#4a4140"/>
      <path d="M55 101Q60 105 65 101" stroke="#4a4140" stroke-width="2" stroke-linecap="round"/>
      <path d="M43 79Q60 86 77 79" stroke="var(--occasion-accent)" stroke-width="6" stroke-linecap="round"/>
    </g>
  </svg>
</template>
<style scoped>
.occasion-mascot{overflow:visible;pointer-events:none}
.mascot-detail{animation:detail-breathe 3.5s ease-in-out infinite}
[data-paused=true] .mascot-detail{animation-play-state:paused}
@keyframes detail-breathe{0%,100%{opacity:.8}50%{opacity:1}}
@media(prefers-reduced-motion:reduce){.mascot-detail{animation:none}}
</style>
