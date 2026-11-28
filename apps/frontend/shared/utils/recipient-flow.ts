

export type ResponseMode = 'greeting' | 'invitation'
export type ChoiceKey = 'date' | 'time' | 'place' | 'food' | 'activity'
export type RecipientStep = 'opening' | 'message' | 'decision' | 'preferences' | 'accepted' | 'declined' | 'finished'
export type RecipientAnswer = Partial<Record<ChoiceKey, string>>
export type FlowEvent = 'open' | 'continue' | 'accept' | 'decline' | 'finish'

export interface ScenarioSettings {
  mode: ResponseMode
}

export const choiceFields: readonly { id: ChoiceKey, label: string, type: 'date' | 'time' | 'text', placeholder: string }[] = [
  { id: 'date', label: 'Дата', type: 'date', placeholder: '' },
  { id: 'time', label: 'Время', type: 'time', placeholder: '' },
  { id: 'place', label: 'Место', type: 'text', placeholder: 'Где встретимся?' },
  { id: 'food', label: 'Еда и напитки', type: 'text', placeholder: 'Что хочется попробовать?' },
  { id: 'activity', label: 'Занятие', type: 'text', placeholder: 'Чем займёмся?' },
]

export function defaultScenario(category: string): ScenarioSettings {
  return { mode: category === 'meeting' ? 'invitation' : 'greeting' }
}

export function transition(step: RecipientStep, event: FlowEvent, settings: ScenarioSettings): RecipientStep {
  if (step === 'opening' && event === 'open') return 'message'
  if (step === 'message' && event === 'continue') return settings.mode === 'invitation' ? 'decision' : 'finished'
  if (step === 'decision' && event === 'accept') return 'preferences'
  if (step === 'decision' && event === 'decline') return 'declined'
  if (step === 'preferences' && event === 'finish') return 'accepted'
  return step
}

export function collectAnswers(fields: readonly ChoiceKey[], answers: RecipientAnswer): RecipientAnswer {
  const result: RecipientAnswer = {}
  for (const field of fields) {
    const value = answers[field]?.trim()
    if (value) result[field] = value
  }
  return result
}
