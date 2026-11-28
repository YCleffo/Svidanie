import { describe, expect, it } from 'vitest'
import { mediaLimits, validateMedia } from '../shared/utils/media-preview'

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
