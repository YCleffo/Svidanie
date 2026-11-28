import { neutralBranding, type PublicBranding } from '#shared/types/branding'

export function useBranding() {
  const { data } = useNuxtData<PublicBranding>('public-branding')
  const branding = computed(() => data.value ?? neutralBranding())
  const displayName = computed(() => branding.value.name?.trim() || 'Открытки и приглашения')
  return { branding, displayName }
}
