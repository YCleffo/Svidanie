import { describe, expect, it } from 'vitest'
import { invitationShare, isShareKind, shareHtml, shareKind, shareText } from '../shared/utils/invitation-share'

describe('invitation sharing', () => {
  it('has a separate preview for every supported occasion', () => {
    expect(shareKind('meeting')).toBe('date')
    expect(shareKind('birthday')).toBe('birthday')
    expect(shareKind('spring')).toBe('spring')
    expect(shareKind('february-23')).toBe('defender')
    expect(shareKind('valentine')).toBe('valentine')
    expect(shareKind('new-year')).toBe('winter')
    expect(shareKind('unknown')).toBe('surprise')
    expect(shareKind('meeting', true)).toBe('surprise')
    const images = Object.values(invitationShare).map(item => item.image)
    expect(new Set(images).size).toBe(images.length)
    expect(isShareKind('__proto__')).toBe(false)
    expect(isShareKind('date')).toBe(true)
  })
  it('writes plain and rich messages with exactly the same safe destination', () => {
    const url = 'https://lovrenta.example/invite/' + 'a'.repeat(43)
    const text = shareText('date', url)
    const html = shareHtml('date', url)
    expect(text).toContain(url)
    expect(html).toContain('href="' + url + '"')
    expect(html).toContain('>Lovrenta</a>')
    expect(shareHtml('date', url, '<custom>\nsecond')).toContain('&lt;custom&gt;<br>second')
    expect(shareText('date', url, 'Custom')).toBe('Custom\n\nLovrenta: ' + url)
    expect(shareHtml('date', url + '?a=1&b=2')).toContain('&amp;b=2')
    expect(() => shareHtml('date', 'javascript:alert(1)')).toThrow()
  })
})
