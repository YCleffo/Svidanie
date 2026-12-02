

export type ResponseMode = 'greeting' | 'invitation'
export type ChoiceKey = 'date' | 'time' | 'place' | 'food' | 'drinks' | 'activity'
export type RecipientStep = 'opening' | 'message' | 'decision' | 'preferences' | 'accepted' | 'declined' | 'finished'
export type RecipientAnswer = Partial<Record<ChoiceKey, string>>
export type FlowEvent = 'open' | 'continue' | 'accept' | 'decline' | 'finish'

export type OptionField = 'place' | 'food' | 'drinks' | 'activity'
export type OpeningMode = 'none' | 'envelope' | 'scheduled' | 'scratch' | 'pin'
export interface Opening {
  mode: OpeningMode
  timing: 'absolute' | 'on_open'
  delay_seconds: number
  hint: string
  scratch_color: string
  pin_question: string
  pin_digits: number
}
export function defaultOpening(mode: OpeningMode = 'envelope'): Opening {
  return { mode, timing: 'absolute', delay_seconds: 60, hint: '', scratch_color: '#D9A7B8', pin_question: '', pin_digits: 6 }
}
export function openingError(opening: Opening, opensAt: string, pin: string, existingPin = false): string {
  if (opening.mode === 'pin' && !(existingPin && !pin) && !/^[0-9]{1,8}$/.test(pin)) return 'Введите цифровой ответ длиной от 1 до 8 цифр.'
  if (opening.mode === 'scheduled' && opening.timing === 'absolute' && (!opensAt || !Number.isFinite(Date.parse(opensAt)) || Date.parse(opensAt) <= Date.now() || Date.parse(opensAt) >= Date.now() + 30 * 86400000)) return 'Укажите будущее время открытия в пределах 30 дней.'
  if (opening.mode === 'scheduled' && opening.timing === 'on_open' && (!Number.isInteger(opening.delay_seconds) || opening.delay_seconds < 60 || opening.delay_seconds > 86400)) return 'Укажите таймер от 1 минуты до 24 часов.'
  return ''
}
export interface ScenarioCustomization {
  opening?: Opening | null
  meeting?: MeetingPlan | null
  titles: Partial<Record<RecipientStep, string>>
  buttons: Partial<Record<FlowEvent, string>>
  options: Partial<Record<OptionField, string[]>>
  photos: Partial<Record<RecipientStep, string>>
}
export interface ScenarioSettings {
  mode: ResponseMode
  scenario?: ScenarioCustomization
}
export function emptyCustomization(): ScenarioCustomization {
  return { titles: {}, buttons: {}, options: {}, photos: {} }
}
export function normalizeCustomization(value: ScenarioCustomization, images: string[]): ScenarioCustomization {
  const result = emptyCustomization()
  if (value.meeting) result.meeting = { owners: { ...value.meeting.owners }, values: collectAnswers(choiceFields.map(field => field.id).filter(key => value.meeting?.owners[key] === 'author'), value.meeting.values), location: value.meeting.owners.place === 'author' ? value.meeting.location ?? null : null }
  if (value.opening) result.opening = { ...value.opening }
  for (const [key, text] of Object.entries(value.titles)) if (text?.trim()) result.titles[key as RecipientStep] = text.trim()
  for (const [key, text] of Object.entries(value.buttons)) if (text?.trim()) result.buttons[key as FlowEvent] = text.trim()
  for (const [key, options] of Object.entries(value.options)) {
    const clean = (options ?? []).map(text => text.trim()).filter(Boolean)
    if (clean.length) result.options[key as OptionField] = clean
  }
  for (const [key, id] of Object.entries(value.photos)) if (id && images.includes(id)) result.photos[key as RecipientStep] = id
  return result
}
export const stageLabels: Record<RecipientStep, string> = { opening: 'Открытие', message: 'Послание', decision: 'Приглашение', preferences: 'Выбор деталей', accepted: 'Согласие', declined: 'Отказ', finished: 'Завершение' }
export const buttonLabels: Record<FlowEvent, string> = { open: 'Открыть', continue: 'Продолжить', accept: 'Да, с удовольствием', decline: 'Нет, спасибо', finish: 'Готово' }


export const choiceFields: readonly { id: ChoiceKey, label: string, type: 'date' | 'time' | 'text', placeholder: string }[] = [
  { id: 'date', label: 'Дата', type: 'date', placeholder: '' },
  { id: 'time', label: 'Время', type: 'time', placeholder: '' },
  { id: 'place', label: 'Место', type: 'text', placeholder: 'Где встретимся?' },
  { id: 'food', label: 'Еда', type: 'text', placeholder: 'Что хочется попробовать?' },
  { id: 'drinks', label: 'Напитки', type: 'text', placeholder: 'Что будем пить?' },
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

export type ChoiceOwner = 'author' | 'recipient'
export interface MeetingPlan {
  owners: Partial<Record<ChoiceKey, ChoiceOwner>>
  values: RecipientAnswer
  location?: import('../types/invitations').MeetingLocation | null
}
export function defaultMeetingPlan(): MeetingPlan { return { owners: {}, values: {}, location: null } }
export const meetingOptions: Record<OptionField, string[]> = {
  place: [],
  food: ['Пицца', 'Бургеры', 'Роллы', 'Паста', 'Стейки', 'Десерты'],
  drinks: ['Кофе', 'Чай', 'Лимонад', 'Сок', 'Коктейли', 'Вода'],
  activity: ['Кино', 'Боулинг', 'Бильярд', 'Прогулка', 'Караоке', 'Квест'],
}
export function meetingPlanError(plan?: MeetingPlan | null): string {
  if (!plan) return ''
  for (const field of choiceFields) {
    if (plan.owners[field.id] !== 'author') continue
    if (!plan.values[field.id]?.trim() && !(field.id === 'place' && plan.location)) return 'Заполни свой выбор: ' + field.label.toLowerCase() + '.'
  }
  return ''
}
export function meetingAnswers(plan: MeetingPlan | null | undefined, answers: RecipientAnswer): RecipientAnswer {
  const result = { ...answers }
  if (plan) for (const field of choiceFields) {
    if (plan.owners[field.id] === 'author') {
      result[field.id] = undefined
      const value = plan.values[field.id]?.trim()
      if (value) result[field.id] = value
    }
  }
  return collectAnswers(choiceFields.map(field => field.id), result)
}
