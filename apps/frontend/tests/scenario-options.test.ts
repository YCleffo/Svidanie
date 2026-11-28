import { describe, expect, it } from 'vitest'
import { choiceFields, collectAnswers, defaultScenario } from '../shared/utils/recipient-flow'

describe('recipient-owned planning', () => {
  it('uses one fixed order and allows free choices', () => {
    expect(choiceFields.map(field => field.id)).toEqual(['date', 'time', 'place', 'food', 'activity'])
    expect(collectAnswers(choiceFields.map(field => field.id), { place: 'Anywhere', food: 'Any food' })).toEqual({ place: 'Anywhere', food: 'Any food' })
  })
  it('keeps holiday greetings distinct from invitations', () => {
    expect(defaultScenario('meeting')).toEqual({ mode: 'invitation' })
    expect(defaultScenario('birthday')).toEqual({ mode: 'greeting' })
    expect(defaultScenario('spring')).toEqual({ mode: 'greeting' })
  })
})
