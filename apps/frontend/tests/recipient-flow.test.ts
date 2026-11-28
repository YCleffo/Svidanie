import { describe, expect, it } from 'vitest'
import { collectAnswers, defaultScenario, transition } from '../shared/utils/recipient-flow'

describe('recipient flow', () => {
  it('runs an invitation including preferences', () => {
    const settings = defaultScenario('meeting')
    expect(transition('opening', 'open', settings)).toBe('message')
    expect(transition('message', 'continue', settings)).toBe('decision')
    expect(transition('decision', 'accept', settings)).toBe('preferences')
    expect(transition('preferences', 'finish', settings)).toBe('accepted')
  })
  it('honors a decline and blocks invalid events', () => {
    const settings = defaultScenario('meeting')
    expect(transition('decision', 'decline', settings)).toBe('declined')
    expect(transition('declined', 'accept', settings)).toBe('declined')
    expect(transition('opening', 'accept', settings)).toBe('opening')
  })
  it('supports greetings and always lets invitation recipients plan', () => {
    expect(transition('message', 'continue', defaultScenario('birthday'))).toBe('finished')
    expect(transition('decision', 'accept', { mode: 'invitation' })).toBe('preferences')
  })
  it('retains only configured, nonempty answers', () => {
    expect(collectAnswers(['place', 'food'], { date: '2026-12-01', place: ' Парк ', food: ' ' })).toEqual({ place: 'Парк' })
  })
})
