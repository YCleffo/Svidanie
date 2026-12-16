import { describe, expect, it } from 'vitest'
import { allAnimations, allThemes, animationLabels, baseThemes, themeAllowed, themeLabels, themeOptions, vividThemes } from '../shared/types/catalog'
import { createPreviewDraft } from '../shared/utils/invitation-preview'

describe('visual template contracts', () => {
  it('has nine base palettes, nine vivid variants and five motion styles with readable labels', () => {
    expect(baseThemes).toEqual(['rose', 'sage', 'cream', 'midnight', 'lavender', 'peach', 'navy', 'olive', 'berry'])
    expect(vividThemes).toEqual(baseThemes.map(theme => theme + '-vivid'))
    expect(allThemes).toHaveLength(18)
    expect(allAnimations).toHaveLength(5)
    expect(allThemes.every(key => Boolean(themeLabels[key]))).toBe(true)
    expect(allAnimations.every(key => Boolean(animationLabels[key]))).toBe(true)
  })
  it('maps vivid themes back to allowed base themes and pairs them in the selector', () => {
    expect(themeAllowed(['rose', 'peach'], 'rose-vivid')).toBe(true)
    expect(themeAllowed(['rose', 'peach'], 'peach-vivid')).toBe(true)
    expect(themeAllowed(['rose', 'peach'], 'navy-vivid')).toBe(false)
    expect(themeOptions(['rose', 'peach'])).toEqual(['rose', 'rose-vivid', 'peach', 'peach-vivid'])
  })
  it('preserves selected template motion and palette in the preview', () => {
    const draft = createPreviewDraft({ id: 'meeting-evening', category_id: 'meeting', version: 1, content: { label: 'Evening', title: 'Meet?', message: 'Hello', themes: ['midnight', 'rose'], default_theme: 'midnight', mode: 'invitation', animation: 'unfold' } })
    expect(draft.theme).toBe('midnight-vivid')
    expect(draft.animation).toBe('unfold')
    expect(draft.templateId).toBe('meeting-evening')
  })
})
