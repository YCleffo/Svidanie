import { mediaLimits, validateMedia, type LocalMedia, type MediaKind } from '#shared/utils/media-preview'

export function useLocalMedia() {
  const media = shallowRef<LocalMedia | null>(null)
  const error = ref('')

  function clear() {
    if (media.value) URL.revokeObjectURL(media.value.url)
    media.value = null
    error.value = ''
  }

  function select(file: File, kind: MediaKind) {
    const issue = validateMedia(file, kind)
    if (issue) {
      error.value = issue === 'format' ? 'Этот формат не поддерживается.' : 'Размер файла должен быть от 1 байта до ' + mediaLimits[kind] / 1024 / 1024 + ' МБ.'
      return false
    }
    clear()
    media.value = { url: URL.createObjectURL(file), name: file.name, kind }
    return true
  }

  onBeforeUnmount(clear)
  return { media, error, select, clear }
}
