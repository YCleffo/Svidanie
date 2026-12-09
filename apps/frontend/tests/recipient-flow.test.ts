import { describe, expect, it } from 'vitest'
import { collectAnswers, defaultOpening, emptyCustomization, normalizeCustomization, openingEffectLabels, transition, type ScenarioSettings } from '../shared/utils/recipient-flow'

const invitation: ScenarioSettings = { mode: 'invitation' }

describe('recipient flow', () => {
  it('persists every opening effect and defaults legacy drafts to confetti', () => {
    const legacy = defaultOpening()
    delete legacy.effect
    expect(normalizeCustomization({ ...emptyCustomization(), opening: legacy }, []).opening?.effect).toBe('confetti')
    for (const effect of Object.keys(openingEffectLabels) as (keyof typeof openingEffectLabels)[]) {
      expect(normalizeCustomization({ ...emptyCustomization(), opening: { ...defaultOpening(), effect } }, []).opening?.effect).toBe(effect)
    }
  })
  it('runs an invitation including preferences', () => {
    expect(transition('opening', 'open', invitation)).toBe('message')
    expect(transition('message', 'continue', invitation)).toBe('decision')
    expect(transition('decision', 'accept', invitation)).toBe('preferences')
    expect(transition('preferences', 'finish', invitation)).toBe('accepted')
  })
  it('honors a decline and blocks invalid events', () => {
    expect(transition('decision', 'decline', invitation)).toBe('declined')
    expect(transition('declined', 'accept', invitation)).toBe('declined')
    expect(transition('opening', 'accept', invitation)).toBe('opening')
  })
  it('supports greetings and always lets invitation recipients plan', () => {
    expect(transition('message', 'continue', { mode: 'greeting' })).toBe('finished')
    expect(transition('decision', 'accept', invitation)).toBe('preferences')
  })
  it('retains only configured, nonempty answers', () => {
    expect(collectAnswers(['place', 'food'], { date: '2026-12-01', place: ' Парк ', food: ' ' })).toEqual({ place: 'Парк' })
  })
})
