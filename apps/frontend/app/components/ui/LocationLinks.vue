<script setup lang="ts">
import { MapPin, ArrowUpRight } from '@lucide/vue'
import type { MeetingLocation } from '#shared/types/invitations'
import { mapLinks } from '#shared/utils/meeting-location'
const props = withDefaults(defineProps<{ place?: string, location?: MeetingLocation | null }>(), { place: '', location: null })
const links = computed(() => mapLinks(props.place, props.location))
</script>
<template>
  <div class="location-links" aria-label="Проверить место на карте">
    <p v-if="location?.address && location.address !== place">{{ location.address }}</p>
    <p v-if="location" class="location-coordinates">{{ location.latitude.toFixed(6) }}, {{ location.longitude.toFixed(6) }}</p>
    <p v-if="location?.source === 'geoapify'" class="location-attribution">Адрес: <a href="https://www.geoapify.com/" target="_blank" rel="noopener noreferrer">Geoapify</a> · <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap</a></p>
    <p v-if="location?.source === 'manual' && location.address" class="location-attribution"><a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap</a></p>
    <a v-for="provider in links" :key="provider.name" class="location-link" :href="provider.href" target="_blank" rel="noopener noreferrer"><MapPin :size="16" aria-hidden="true" /><span>{{ provider.name }}</span><ArrowUpRight :size="16" aria-hidden="true" /></a>
  </div>
</template>
<style scoped>
.location-links{display:grid;gap:4px;width:100%;text-align:left;min-width:0}
.location-links p{margin:3px 0;font-size:.78rem;color:var(--muted);overflow-wrap:anywhere}
.location-link{display:flex;align-items:center;gap:9px;min-height:42px;padding:8px;border-radius:10px;color:var(--brand-primary);font-size:.85rem;text-decoration:none;transition:background-color .26s ease}
.location-link span{flex:1;min-width:0;overflow-wrap:anywhere}
.location-link:hover{background:var(--occasion-soft,#f0e9ed)}
.location-coordinates{font-variant-numeric:tabular-nums}
</style>