<script setup lang="ts">
import InvitationCard from './InvitationCard.vue'
import LocalMediaPreview from './LocalMediaPreview.vue'
import { splitMedia, type LocalMedia, type MediaLayout } from '#shared/utils/media-preview'
import type { PreviewDraft } from '#shared/utils/invitation-preview'
const props = withDefaults(defineProps<{ draft: PreviewDraft, items: LocalMedia[], layout?: MediaLayout, live?: boolean, active?: boolean, showSeparate?: boolean, showAudio?: boolean }>(), { active: true, layout: undefined })
const media = computed(() => splitMedia(props.items, props.layout))
</script>
<template>
  <LocalMediaPreview v-for="item in media.above" :key="item.url" :media="item" :active="active" data-media-placement="above" />
  <InvitationCard :draft="draft" :live="live" :background-media="media.background" :active="active" />
  <LocalMediaPreview v-for="item in media.below" :key="item.url" :media="item" :active="active" data-media-placement="below" />
  <template v-if="showSeparate">
    <LocalMediaPreview v-for="item in media.separate" :key="item.url" :media="item" :active="active" data-media-placement="step" />
  </template>
  <template v-if="showAudio">
    <LocalMediaPreview v-for="item in media.audio" :key="item.url" :media="item" :active="active" />
  </template>
</template>
