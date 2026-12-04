import { describe, expect, it } from 'vitest'
import { allAnimations, allThemes, animationLabels, themeLabels } from '../shared/types/catalog'
import { createPreviewDraft } from '../shared/utils/invitation-preview'

describe('visual template contracts', () => {
  it('has nine palettes and five motion styles with readable labels', () => {
    expect(allThemes).toEqual(['rose', 'sage', 'cream', 'midnight', 'lavender', 'peach', 'navy', 'olive', 'berry'])
    expect(allAnimations).toHaveLength(5)
    expect(allThemes.every(key => Boolean(themeLabels[key]))).toBe(true)
    expect(allAnimations.every(key => Boolean(animationLabels[key]))).toBe(true)
  })
  it('preserves selected template motion and palette in the preview', () => {
    const draft = createPreviewDraft({ id: 'meeting-evening', category_id: 'meeting', version: 1, content: { label: 'Evening', title: 'Meet?', message: 'Hello', themes: ['midnight', 'rose'], default_theme: 'midnight', mode: 'invitation', animation: 'unfold' } })
    expect(draft.theme).toBe('midnight')
    expect(draft.animation).toBe('unfold')
    expect(draft.templateId).toBe('meeting-evening')
  })
})
