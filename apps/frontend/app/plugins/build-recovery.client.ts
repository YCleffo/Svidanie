export default defineNuxtPlugin(nuxtApp => {
  const recovery = useState<'update' | 'chunk' | null>('build-recovery', () => null)
  nuxtApp.hook('app:manifest:update', () => {
    if (!recovery.value) recovery.value = 'update'
  })
  nuxtApp.hook('app:chunkError', () => {
    recovery.value = 'chunk'
  })
})
