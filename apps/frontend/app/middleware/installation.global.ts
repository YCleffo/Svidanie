import { setupDestination, type InstallationPublic } from '#shared/types/installation'

export default defineNuxtRouteMiddleware(async (to) => {
  if (import.meta.server) return
  const destination = setupDestination(to.path)
  if (!destination) return
  const required = useState<boolean>('installation-required', () => false)
  try {
    const state = await $fetch<InstallationPublic>('/internal/installation', { retry: 0, timeout: 5000 })
    required.value = state.required
    if (state.required) return navigateTo(destination, { replace: true })
  } catch {
    // The backend and Nitro both fail closed independently of client navigation.
    return navigateTo(destination, { replace: true })
  }
})
