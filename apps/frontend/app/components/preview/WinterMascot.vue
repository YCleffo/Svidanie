<script setup lang="ts">
defineProps<{ still?: boolean }>()
const disabled = useState('ambient-disabled', () => false)
</script>
<template>
  <svg class="winter-mascot" :data-paused="disabled || still" viewBox="0 0 120 126" fill="none" aria-hidden="true">
    <ellipse cx="60" cy="116" rx="38" ry="6" fill="#b1c9dc" opacity=".35"/>
    <g class="snow-body">
      <path d="m31 86-19-13m76 10 20-17" stroke="#8f5a48" stroke-width="5" stroke-linecap="round"/>
      <ellipse cx="60" cy="88" rx="35" ry="29" fill="#fff" stroke="#d8e7f0" stroke-width="2"/>
      <circle cx="60" cy="47" r="27" fill="#fff" stroke="#d8e7f0" stroke-width="2"/>
      <path d="M36 31q3-22 25-22 21 1 25 24" fill="var(--occasion-accent,#3b719c)"/>
      <path d="M32 33q27-8 57 0" stroke="var(--occasion-soft,#dcecf9)" stroke-width="10" stroke-linecap="round"/>
      <circle cx="62" cy="8" r="8" fill="#fff" stroke="#d8e7f0"/>
      <circle cx="50" cy="45" r="3" fill="#403443"/><circle cx="70" cy="45" r="3" fill="#403443"/>
      <ellipse cx="43" cy="54" rx="5" ry="3" fill="#ffc1d3"/><ellipse cx="77" cy="54" rx="5" ry="3" fill="#ffc1d3"/>
      <path d="m59 49 17 6-17 3Z" fill="#f7a74d"/><path d="M53 62q7 6 14 0" stroke="#403443" stroke-width="2.5" stroke-linecap="round"/>
      <path d="M35 70q25 12 50 0" stroke="var(--occasion-accent,#3b719c)" stroke-width="12" stroke-linecap="round"/>
      <path d="m78 73 8 22-13 4-6-22" fill="var(--occasion-accent,#3b719c)"/>
      <circle cx="60" cy="91" r="3" fill="#a9c3d7"/><circle cx="60" cy="104" r="3" fill="#a9c3d7"/>
    </g>
    <path class="snow-heart" d="M99 29c-13-10-22 5 0 18 22-13 13-28 0-18Z" fill="var(--occasion-accent,#3b719c)"/>
  </svg>
</template>
<style scoped>
.winter-mascot { overflow:visible; pointer-events:none; }
.snow-body { transform-origin:60px 110px;  }
.snow-heart { transform-origin:99px 32px; animation:mascot-heart 3.2s ease-in-out infinite; }
[data-paused=true] * { animation-play-state:paused; }
@keyframes mascot-heart { 0%,100%{transform:translateY(0);opacity:.5}50%{transform:translateY(-5px);opacity:1} }
@media(prefers-reduced-motion:reduce){.snow-body,.snow-heart{animation:none}}
</style>
