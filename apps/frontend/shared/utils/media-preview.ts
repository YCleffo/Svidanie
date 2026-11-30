export type MediaKind = 'image' | 'audio' | 'video'

export interface LocalMedia {
  readonly id?: string
  readonly url: string
  readonly name: string
  readonly kind: MediaKind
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
