import { describe, expect, it } from 'vitest'
import { DraftHistory } from '../shared/utils/draft-history'
import { freshDraft, draftMaxAge } from '../shared/utils/draft-storage'

describe('constructor history', () => {
  it('coalesces typing but preserves distinct editing operations', () => {
    const history = new DraftHistory()
    history.reset('start')
    history.record('a', 'message', 1000)
    history.record('ab', 'message', 1100)
    history.record('abc', 'message', 1200)
    history.record('theme', '', 1300)
    expect(history.undo()).toBe('abc')
    expect(history.undo()).toBe('start')
    expect(history.redo()).toBe('abc')
    history.record('changed')
    expect(history.canRedo).toBe(false)
  })
  it('bounds history to 50 entries', () => {
    const history = new DraftHistory()
    history.reset('0')
    for (let i = 1; i <= 70; i++) history.record(String(i))
    let count = 0
    while (history.canUndo) { history.undo(); count++ }
    expect(count).toBe(50)
    expect(history.current).toBe('20')
    history.reset('new')
    expect(history.canUndo).toBe(false)
    expect(history.canRedo).toBe(false)
  })
  it('does not merge changes after a pause or across fields', () => {
    const history = new DraftHistory()
    history.reset('0')
    history.record('1', 'recipient', 1000)
    history.record('2', 'recipient', 1800)
    history.record('3', 'message', 1900)
    expect(history.undo()).toBe('2')
    expect(history.undo()).toBe('1')
    expect(history.undo()).toBe('0')
  })
})

describe('device recovery', () => {
  it('accepts only timestamps within the last 24 hours', () => {
    const now = 100000000
    expect(freshDraft(now, now)).toBe(true)
    expect(freshDraft(now - draftMaxAge, now)).toBe(true)
    for (const invalid of [now + 1, now - draftMaxAge - 1, '100000000', NaN, null]) expect(freshDraft(invalid, now)).toBe(false)
  })
})
