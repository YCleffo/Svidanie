import { describe, expect, it } from 'vitest'
import { choiceFields, collectAnswers, meetingAnswers, defaultMeetingPlan, meetingPlanError, normalizeCustomization, emptyCustomization, defaultMeetingOptions, meetingOptions, transition } from '../shared/utils/recipient-flow'

describe('recipient-owned planning', () => {
  it('uses one fixed order and allows free choices', () => {
    expect(choiceFields.map(field => field.id)).toEqual(['date', 'time', 'place', 'food', 'drinks', 'activity'])
    expect(collectAnswers(choiceFields.map(field => field.id), { place: 'Anywhere', food: 'Any food' })).toEqual({ place: 'Anywhere', food: 'Any food' })
  })
  it('opens a holiday gift instead of asking for an invitation decision', () => {
    const scenario = { ...emptyCustomization(), gift: { kind: 'birthday' as const, surprise: 'Сюрприз', handover: '' } }
    expect(transition('message', 'continue', { mode: 'greeting', scenario })).toBe('gift')
    expect(transition('gift', 'reveal', { mode: 'greeting', scenario })).toBe('wish')
    expect(transition('message', 'continue', { mode: 'invitation' })).toBe('decision')
  })
})


describe('mixed meeting planning', () => {
  it('starts with independent copies of all presets and preserves explicit empty lists', () => {
    const options = defaultMeetingOptions()
    expect(options.place).toEqual(meetingOptions.place)
    expect(options.food).toEqual(meetingOptions.food)
    expect(options.drinks).toEqual(meetingOptions.drinks)
    expect(options.activity).toEqual(meetingOptions.activity)
    options.food!.splice(0)
    expect(defaultMeetingOptions().food).toEqual(meetingOptions.food)
    const normalized = normalizeCustomization({ ...emptyCustomization(), meeting: defaultMeetingPlan(), options }, [])
    expect(normalized.options.food).toEqual([])
    expect(normalized.options.activity).toEqual(meetingOptions.activity)
  })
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
