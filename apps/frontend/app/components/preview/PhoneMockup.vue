<script setup lang="ts">
import { BatteryFull, SignalHigh, Wifi } from '@lucide/vue'

const props = withDefaults(defineProps<{ immersive?: boolean }>(), { immersive: false })
const screen = useTemplateRef<HTMLElement>('screen')
const scale = ref(1)
let observer: ResizeObserver | undefined

function measure() {
  const width = screen.value?.clientWidth ?? 0
  if (width > 0) scale.value = width / 390
}

onMounted(() => {
  measure()
  if (!screen.value || !('ResizeObserver' in window)) return
  observer = new ResizeObserver(measure)
  observer.observe(screen.value)
})

onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div class="phone-mockup" role="group" aria-label="Макет экрана телефона">
    <div class="phone-frame">
      <div ref="screen" class="phone-screen">
        <div class="phone-viewport" :style="{ '--phone-scale': scale }">
          <div v-if="!props.immersive" class="phone-status" aria-hidden="true">
            <span>9:41</span>
            <span class="phone-island" />
            <span class="phone-status-icons"><SignalHigh :size="13" :stroke-width="2.4" /><Wifi :size="13" :stroke-width="2.4" /><BatteryFull :size="15" :stroke-width="2.2" /></span>
          </div>
          <div class="phone-content">
            <slot />
          </div>
          <span class="phone-home" aria-hidden="true" />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.phone-mockup{width:min(100%,320px);min-width:0;margin-inline:auto}
.phone-frame{position:relative;padding:9px;border-radius:44px;background:linear-gradient(155deg,#302b33 0%,#151318 48%,#272229 100%);box-shadow:0 24px 42px -26px color-mix(in srgb,var(--ink) 55%,transparent),0 0 0 1px color-mix(in srgb,#fff 18%,transparent) inset,0 -1px 0 color-mix(in srgb,#fff 10%,transparent) inset}
.phone-frame::before,.phone-frame::after{content:"";position:absolute;width:2px;border-radius:2px;background:color-mix(in srgb,#fff 22%,#302b33)}
.phone-frame::before{inset-block:96px auto;inset-inline-start:-2px;height:34px}
.phone-frame::after{inset-block:150px auto;inset-inline-start:-2px;height:58px}
.phone-screen{position:relative;width:100%;aspect-ratio:390/844;overflow:hidden;border-radius:36px;background-color:var(--theme-page-bg,var(--page,#fff));background-image:var(--page-texture);background-repeat:repeat;background-size:96px 96px;box-shadow:0 0 0 1px color-mix(in srgb,var(--ink) 18%,transparent)}
.phone-viewport{position:relative;display:flex;flex-direction:column;width:390px;height:844px;zoom:var(--phone-scale,1);background-color:var(--theme-page-bg,var(--page,#fff));background-image:var(--page-texture);background-repeat:repeat;background-size:96px 96px;color:var(--ink)}
.phone-status{position:relative;z-index:2;display:flex;flex:none;align-items:center;justify-content:space-between;height:42px;padding:11px 22px 0;font-size:13px;font-weight:750;letter-spacing:.01em}
.phone-island{position:absolute;top:8px;left:50%;width:98px;height:26px;border-radius:999px;background:#121014;translate:-50% 0}
.phone-status-icons{display:flex;align-items:center;gap:4px}
.phone-status-icons svg{display:block}
.phone-content{--phone-pad-top:2px;--phone-pad-inline:12px;--phone-pad-bottom:26px;position:relative;flex:1;min-height:0;overflow-x:hidden;overflow-y:auto;overscroll-behavior-y:auto;scrollbar-width:none;-ms-overflow-style:none;padding:var(--phone-pad-top) var(--phone-pad-inline) var(--phone-pad-bottom)}
.phone-content::-webkit-scrollbar{display:none;width:0;height:0}
.phone-home{position:absolute;bottom:8px;left:50%;z-index:3;width:118px;height:4px;border-radius:999px;background:color-mix(in srgb,var(--ink) 26%,transparent);translate:-50% 0;pointer-events:none}
.phone-content :deep(.recipient-experience){min-height:100%}
.phone-content :deep(.recipient-experience[data-scratch]){margin:calc(0px - var(--phone-pad-top)) calc(0px - var(--phone-pad-inline)) calc(0px - var(--phone-pad-bottom));min-height:calc(100% + var(--phone-pad-top) + var(--phone-pad-bottom))}
.phone-content :deep(.recipient-progress){margin-top:0;padding-top:4px}
.phone-content :deep(.invitation-card){min-height:0}
.phone-content :deep(.invitation-card h2),.phone-content :deep(.invitation-card .card-title-measure){font-size:1.6rem}
@media(prefers-reduced-motion:reduce){.phone-mockup *{scroll-behavior:auto}}
</style>
