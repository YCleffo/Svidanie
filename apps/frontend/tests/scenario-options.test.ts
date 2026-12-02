import { describe, expect, it } from 'vitest'
import { choiceFields, collectAnswers, defaultScenario, meetingAnswers, defaultMeetingPlan, meetingPlanError, normalizeCustomization, emptyCustomization } from '../shared/utils/recipient-flow'

describe('recipient-owned planning', () => {
  it('uses one fixed order and allows free choices', () => {
    expect(choiceFields.map(field => field.id)).toEqual(['date', 'time', 'place', 'food', 'drinks', 'activity'])
    expect(collectAnswers(choiceFields.map(field => field.id), { place: 'Anywhere', food: 'Any food' })).toEqual({ place: 'Anywhere', food: 'Any food' })
  })
  it('keeps holiday greetings distinct from invitations', () => {
    expect(defaultScenario('meeting')).toEqual({ mode: 'invitation' })
    expect(defaultScenario('birthday')).toEqual({ mode: 'greeting' })
    expect(defaultScenario('spring')).toEqual({ mode: 'greeting' })
  })
})


describe('mixed meeting planning', () => {
  it('merges fixed author values without allowing recipient overrides', () => {
    const plan = defaultMeetingPlan()
    plan.owners.food = 'author'
    plan.values.food = 'Пицца'
    expect(meetingAnswers(plan, { food: 'Бургеры', drinks: 'Чай' })).toEqual({ food: 'Пицца', drinks: 'Чай' })
    expect(meetingPlanError(plan)).toBe('')
    plan.owners.time = 'author'
    expect(meetingPlanError(plan)).not.toBe('')
  })
  it('does not persist stale recipient-owned values or coordinates', () => {
    const plan = defaultMeetingPlan()
    plan.values.place = 'Старое место'
    plan.location = { latitude: 56, longitude: 60, address: '', source: 'manual' }
    expect(normalizeCustomization({ ...emptyCustomization(), meeting: plan }, []).meeting).toEqual(defaultMeetingPlan())
  })
})
