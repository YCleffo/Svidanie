<script setup lang="ts">
import L from 'leaflet'
import { Plus, Minus, LocateFixed, LoaderCircle } from '@lucide/vue'
import 'leaflet/dist/leaflet.css'
import type { MeetingLocation } from '#shared/types/invitations'
import { point } from '#shared/utils/meeting-location'
const props = withDefaults(defineProps<{ location?: MeetingLocation | null, apiKey?: string }>(), { location: null, apiKey: '' })
const emit = defineEmits<{ select: [location: MeetingLocation] }>()
const container = useTemplateRef<HTMLElement>('container')
const failed = ref(false)
const locating = ref(false)
const locationError = ref('')
let locationRequest = 0
let observer: ResizeObserver | undefined
function cancelLocate() {
  locationRequest++
  locating.value = false
}
function locate() {
  if (locating.value) return
  locationError.value = ''
  if (!window.isSecureContext || !navigator.geolocation) {
    locationError.value = 'Геолокация доступна через HTTPS или localhost.'
    return
  }
  const request = ++locationRequest
  locating.value = true
  navigator.geolocation.getCurrentPosition(position => {
    if (request !== locationRequest || !map) return
    locating.value = false
    const value = point(position.coords.latitude, position.coords.longitude)
    if (!value) { locationError.value = 'Не удалось определить местоположение.'; return }
    map.setView([value.latitude, value.longitude], 16)
    emit('select', value)
  }, error => {
    if (request !== locationRequest) return
    locating.value = false
    locationError.value = error.code === 1 ? 'Нет доступа к геолокации. Выберите точку вручную.' : 'Не удалось определить местоположение. Попробуйте снова.'
  }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 })
}
let map: L.Map | undefined
let marker: L.Marker | undefined
let layer: L.TileLayer | undefined
const coordinates = ref('')
const advanced = ref(false)
const invalidCoordinates = ref(false)
function zoom(delta: number) { map?.setZoom((map?.getZoom() ?? 2) + delta) }
function selected(lat: number, lon: number) {
  cancelLocate()
  locationError.value = ''
  const value = point(lat, ((lon + 180) % 360 + 360) % 360 - 180)
  if (value) emit('select', value)
}
function sync() {
  if (!map) return
  const value = props.location
  if (!value) { marker?.remove(); marker = undefined; coordinates.value = ''; return }
  coordinates.value = value.latitude + ', ' + value.longitude
  const position = L.latLng(value.latitude, value.longitude)
  if (!marker) {
    marker = L.marker(position, { draggable: true, icon: L.divIcon({ className: 'lovrenta-map-pin', html: '<span></span>', iconSize: [30, 36], iconAnchor: [15, 36] }) }).addTo(map)
    marker.on('dragend', () => { const p = marker?.getLatLng(); if (p) selected(p.lat, p.lng) })
  } else marker.setLatLng(position)
  if (value.source === 'geoapify' && map.getZoom() < 15) map.setView(position, 15)
  else if (!map.getBounds().contains(position)) map.panTo(position)
}
function enterCoordinates() {
  const parts = coordinates.value.trim().split(/\s*,\s*/)
  invalidCoordinates.value = false
  if (parts.length !== 2 || !parts[0] || !parts[1]) { invalidCoordinates.value = true; return }
  const value = point(Number(parts[0]), Number(parts[1]))
  if (!value) { invalidCoordinates.value = true; return }
  cancelLocate()
  locationError.value = ''
  map?.setView([value.latitude, value.longitude], 15)
  emit('select', value)
  advanced.value = false
}
onMounted(() => {
  if (!container.value) return
  map = L.map(container.value, { scrollWheelZoom: false, zoomControl: false, attributionControl: true }).setView(props.location ? [props.location.latitude, props.location.longitude] : [20, 0], props.location ? 15 : 2)
  map.attributionControl.setPrefix(false)
  const url = props.apiKey ? 'https://maps.geoapify.com/v1/tile/osm-bright/{z}/{x}/{y}.png?apiKey=' + encodeURIComponent(props.apiKey) : 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
  const osm = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>'
  layer = L.tileLayer(url, { maxZoom: 19, referrerPolicy: 'origin', attribution: (props.apiKey ? '<a href="https://www.geoapify.com/" target="_blank" rel="noopener noreferrer">Geoapify</a> | ' : '') + osm }).addTo(map)
  layer.on('tileerror', () => { failed.value = true })
  map.on('click', event => selected(event.latlng.lat, event.latlng.lng))
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(() => {
      if (container.value && container.value.offsetWidth > 0 && container.value.offsetHeight > 0) map?.invalidateSize()
    })
    observer.observe(container.value)
  }
  sync()
})
watch(() => props.location, () => { if (locating.value) cancelLocate(); sync() }, { deep: true })
onBeforeUnmount(() => { observer?.disconnect(); observer = undefined; cancelLocate(); map?.remove(); map = undefined; marker = undefined; layer = undefined })
</script>
<template>
  <div class="meeting-map">
    <div class="meeting-map-wrap">
      <div ref="container" class="meeting-map-surface" role="region" aria-label="Карта выбора места" />
      <div class="meeting-map-zoom">
        <button type="button" class="meeting-map-locate" aria-label="Моё местоположение" title="Моё местоположение" :disabled="locating" :aria-busy="locating" @click="locate"><LoaderCircle v-if="locating" :size="20" class="meeting-map-spinner" aria-hidden="true" /><LocateFixed v-else :size="20" aria-hidden="true" /></button>
        <button type="button" aria-label="Приблизить карту" @click="zoom(1)"><Plus :size="20" aria-hidden="true" /></button>
        <button type="button" aria-label="Отдалить карту" @click="zoom(-1)"><Minus :size="20" aria-hidden="true" /></button>
      </div>
    </div>
    <p v-if="locationError" class="meeting-map-note" role="status">{{ locationError }}</p>
    <p v-if="failed" class="meeting-map-note" role="status">Карта временно недоступна.</p>
    <div class="meeting-map-caption">
      <span>{{ location ? 'Метка установлена' : 'Нажмите на карту' }}</span>
      <button type="button" :aria-expanded="advanced" @click="advanced = !advanced">Координаты</button>
    </div>
    <template v-if="advanced">
      <label class="meeting-map-note">Координаты (широта, долгота)<input v-model="coordinates" class="ui-input" placeholder="55.7558, 37.6176" :aria-invalid="invalidCoordinates" @keydown.enter.prevent="enterCoordinates"></label>
      <p v-if="invalidCoordinates" class="meeting-map-note" role="alert">Проверьте широту и долготу.</p>
      <button type="button" class="meeting-map-apply" @click="enterCoordinates">Установить точку</button>
    </template>
  </div>
</template>
<style scoped>
.meeting-map{display:grid;gap:6px;min-width:0}
.meeting-map-wrap{position:relative;isolation:isolate}
.meeting-map-surface{height:clamp(240px,38vh,340px);isolation:isolate;z-index:0;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#eef1ed}
.meeting-map-zoom{position:absolute;top:10px;right:10px;display:grid;gap:4px;z-index:1}
.meeting-map-zoom button{display:grid;place-items:center;width:38px;height:38px;border-radius:11px;background:var(--surface,#fff);color:var(--brand-primary);box-shadow:0 2px 9px #0002;transition:background-color .2s ease}
.meeting-map-zoom button:hover{background:var(--occasion-soft,#f0e9ed)}
.meeting-map-note,.meeting-map-caption{font-size:.75rem;line-height:1.45;color:var(--muted);margin:0}
.meeting-map-note{display:grid;gap:5px}
.meeting-map-caption{display:flex;justify-content:space-between;gap:8px;align-items:center}
.meeting-map-caption button{text-decoration:underline;text-underline-offset:3px;padding:4px 0}
.meeting-map-apply{padding:9px;border-radius:10px;background:var(--occasion-soft,#f0e9ed);color:var(--brand-primary);font-weight:650;font-size:.82rem}
.meeting-map-surface :deep(.lovrenta-map-pin span){display:block;width:28px;height:28px;border:3px solid white;border-radius:50% 50% 50% 0;background:var(--brand-primary,#a7466d);transform:rotate(-45deg);box-shadow:0 2px 8px #0005}
.meeting-map-surface :deep(.leaflet-control-attribution){font-size:11px;background:#ffffffe8;color:#444;border-radius:5px 0 0 0;padding:1px 5px}
.meeting-map-surface :deep(.leaflet-control-attribution a){color:#444}
.meeting-map-zoom .meeting-map-locate{margin-bottom:5px}
.meeting-map-locate:disabled{opacity:.65;cursor:wait}
.meeting-map-spinner{animation:meeting-map-spin 1s linear infinite}
@keyframes meeting-map-spin{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:reduce){.meeting-map-spinner{animation:none}}
</style>
