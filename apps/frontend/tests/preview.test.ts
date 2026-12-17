import { describe, expect, it } from 'vitest'
import { cardColorVars, type PublishedTemplate } from '../shared/types/catalog'
import { createPreviewDraft, previewTitle } from '../shared/utils/invitation-preview'

const template: PublishedTemplate = { id: 'test', category_id: 'new', version: 3, content: { label: 'Test', title: 'С днём рождения!', message: 'Hello', themes: ['sage'], default_theme: 'sage', mode: 'greeting', animation: 'fade' } }

describe('preview draft', () => {
  it('creates independent drafts', () => {
    const first = createPreviewDraft(template)
    first.recipient = 'Test'
    expect(createPreviewDraft(template).recipient).toBe('')
  })
  it('uses published content and trims the recipient', () => {
    const draft = createPreviewDraft(template)
    expect(draft.version).toBe(3)
    expect(draft.theme).toBe('sage-vivid')
    draft.recipient = ' Саша '
    expect(previewTitle(draft)).toBe('Саша, с днём рождения!')
  })
  it('carries the template palette into the draft', () => {
    const colors = { accent: '#80364a', surface: '#f8e3e7', ink: '#80364a' }
    const withPalette: PublishedTemplate = { ...template, content: { ...template.content, colors } }
    const draft = createPreviewDraft(withPalette)
    expect(draft.colors).toEqual(colors)
    expect(cardColorVars(draft.colors)['--card-bg']).toBe(colors.surface)
    expect(cardColorVars(null)).toEqual({})
  })
})
