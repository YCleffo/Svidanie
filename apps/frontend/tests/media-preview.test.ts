import { describe, expect, it } from 'vitest'
import { mediaLimits, validateMedia, persistMediaLayout, splitMedia, type LocalMedia } from '../shared/utils/media-preview'

describe('local media validation', () => {
  it('accepts supported files at the size boundary', () => {
    expect(validateMedia({ type: 'image/png', size: mediaLimits.image }, 'image')).toBeNull()
    expect(validateMedia({ type: 'audio/mpeg', size: 1 }, 'audio')).toBeNull()
    expect(validateMedia({ type: 'video/mp4', size: 1 }, 'video')).toBeNull()
  })
  it('rejects active content and mismatched types', () => {
    expect(validateMedia({ type: 'image/svg+xml', size: 1 }, 'image')).toBe('format')
    expect(validateMedia({ type: 'video/mp4', size: 1 }, 'image')).toBe('format')
  })
  it('rejects empty and oversized files', () => {
    expect(validateMedia({ type: 'image/png', size: 0 }, 'image')).toBe('size')
    expect(validateMedia({ type: 'video/mp4', size: mediaLimits.video + 1 }, 'video')).toBe('size')
  })
})

describe('media placement', () => {
  const items: LocalMedia[] = [
    { id: 'one', url: '/one', name: 'One', kind: 'image' },
    { id: 'two', url: '/two', name: 'Two', kind: 'video' },
    { id: 'three', url: '/three', name: 'Three', kind: 'image' },
    { id: 'music', url: '/music', name: 'Music', kind: 'audio' },
  ]
  it('separates visuals and music without duplicates', () => {
    const result = splitMedia(items, { one: 'background', two: 'step', three: 'above', music: 'background' })
    expect(result.background?.id).toBe('one')
    expect(result.separate.map(item => item.id)).toEqual(['two'])
    expect(result.above.map(item => item.id)).toEqual(['three'])
    expect(result.audio.map(item => item.id)).toEqual(['music'])
    expect(result.below).toEqual([])
    expect(splitMedia(items).below).toEqual(items.slice(0, 3))
  })
  it('keeps only attached IDs and remaps pending files', () => {
    expect(persistMediaLayout({ 'pending-1': 'background', removed: 'above', second: 'step' }, ['first', 'second'], { 'pending-1': 'first' })).toEqual({ first: 'background', second: 'step' })
  })
  it('places audio explicitly without changing legacy audio without a placement', () => {
    expect(splitMedia(items, { music: 'above' }).above).toEqual([items[3]])
    expect(splitMedia(items, { music: 'below' }).below).toEqual(items)
    expect(splitMedia(items, { music: 'step' }).separate).toEqual([items[3]])
    expect(splitMedia(items).audio).toEqual([items[3]])
  })
})
