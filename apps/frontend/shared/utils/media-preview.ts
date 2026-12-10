export type MediaKind = 'image' | 'audio' | 'video'

export interface LocalMedia {
  readonly id?: string
  readonly url: string
  readonly name: string
  readonly kind: MediaKind
}

export type MediaPlacement = 'above' | 'below' | 'background' | 'step'
export type MediaLayout = Record<string, MediaPlacement>
export function mediaKey(item: LocalMedia): string { return item.id ?? 'local' }
export function splitMedia(items: readonly LocalMedia[], layout?: MediaLayout) {
  const result = { above: [] as LocalMedia[], below: [] as LocalMedia[], separate: [] as LocalMedia[], audio: [] as LocalMedia[], background: undefined as LocalMedia | undefined }
  for (const item of items) {
    const placement = layout?.[mediaKey(item)]
    if (item.kind === 'audio' && (!placement || placement === 'background')) { result.audio.push(item); continue }
    if (placement === 'background' && !result.background) result.background = item
    else if (placement === 'above') result.above.push(item)
    else if (placement === 'step') result.separate.push(item)
    else result.below.push(item)
  }
  return result
}
export function persistMediaLayout(layout: MediaLayout | undefined, ids: readonly string[], remap: Record<string, string> = {}): MediaLayout {
  const result: MediaLayout = {}
  for (const [key, placement] of Object.entries(layout ?? {})) {
    const id = remap[key] ?? key
    if (ids.includes(id)) result[id] = placement
  }
  return result
}

export const mediaLimits: Record<MediaKind, number> = {
  image: 10 * 1024 * 1024,
  audio: 20 * 1024 * 1024,
  video: 50 * 1024 * 1024,
}

const allowed: Record<MediaKind, readonly string[]> = {
  image: ['image/jpeg', 'image/png', 'image/webp', 'image/gif', 'image/avif'],
  audio: ['audio/mpeg', 'audio/wav', 'audio/x-wav', 'audio/ogg', 'audio/mp4', 'audio/webm'],
  video: ['video/mp4', 'video/webm', 'video/quicktime'],
}

export function validateMedia(file: Pick<File, 'type' | 'size'>, kind: MediaKind): 'format' | 'size' | null {
  if (!allowed[kind].includes(file.type)) return 'format'
  if (file.size <= 0 || file.size > mediaLimits[kind]) return 'size'
  return null
}
