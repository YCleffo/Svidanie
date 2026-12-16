import type { LocalMedia, MediaLayout } from './media-preview'

export type ResponseMode = 'greeting' | 'invitation'
export type ChoiceKey = 'date' | 'time' | 'place' | 'food' | 'drinks' | 'activity'
export type RecipientStep = 'opening' | 'message' | 'decision' | 'preferences' | 'accepted' | 'declined' | 'finished' | 'gift' | 'wish'
export type RecipientAnswer = Partial<Record<ChoiceKey, string>>
export type FlowEvent = 'open' | 'continue' | 'accept' | 'decline' | 'finish' | 'reveal'

export type OptionField = 'place' | 'food' | 'drinks' | 'activity'
export function isOptionField(field: ChoiceKey): field is OptionField {
  return field !== 'date' && field !== 'time'
}
export type OpeningMode = 'none' | 'envelope' | 'scheduled' | 'scratch' | 'pin'
export const openingEffectLabels = { none: 'Без эффекта', confetti: 'Конфетти', hearts: 'Сердечки', sparkles: 'Искры', stars: 'Звёзды', petals: 'Лепестки', balloons: 'Шары' } as const
export type OpeningEffect = keyof typeof openingEffectLabels
export interface Opening {
  effect?: OpeningEffect
  mode: OpeningMode
  timing: 'absolute' | 'on_open'
  delay_seconds: number
  hint: string
  scratch_color: string
  pin_question: string
  pin_digits: number
}
export function defaultOpening(mode: OpeningMode = 'scratch'): Opening {
  return { mode, effect: 'confetti', timing: 'absolute', delay_seconds: 60, hint: '', scratch_color: '#D9A7B8', pin_question: '', pin_digits: 6 }
}
export function openingError(opening: Opening, opensAt: string, pin: string, existingPin = false): string {
  if (opening.mode === 'pin' && !(existingPin && !pin) && !/^[0-9]{1,8}$/.test(pin)) return 'Введите цифровой ответ длиной от 1 до 8 цифр.'
  if (opening.mode === 'scheduled' && opening.timing === 'absolute' && (!opensAt || !Number.isFinite(Date.parse(opensAt)) || Date.parse(opensAt) <= Date.now() || Date.parse(opensAt) >= Date.now() + 30 * 86400000)) return 'Укажите будущее время открытия в пределах 30 дней.'
  if (opening.mode === 'scheduled' && opening.timing === 'on_open' && (!Number.isInteger(opening.delay_seconds) || opening.delay_seconds < 60 || opening.delay_seconds > 86400)) return 'Укажите таймер от 1 минуты до 24 часов.'
  return ''
}
export interface ExtraPage { title: string, message: string, photo_id?: string | null }
export function visibleExtraPages(pages?: ExtraPage[]): ExtraPage[] {
  return (pages ?? []).map(page => ({ title: page.title.trim(), message: page.message.trim(), ...(page.photo_id ? { photo_id: page.photo_id } : {}) })).filter(page => page.title || page.message || page.photo_id)
}
export interface ScenarioCustomization {
  pages?: ExtraPage[]
  opening?: Opening | null
  meeting?: MeetingPlan | null
  gift?: GiftPlan | null
  titles: Partial<Record<RecipientStep, string>>
  buttons: Partial<Record<FlowEvent, string>>
  options: Partial<Record<OptionField, string[]>>
  photos: Partial<Record<RecipientStep, string>>
  media_layout?: MediaLayout
}
export interface ScenarioSettings {
  mode: ResponseMode
  scenario?: ScenarioCustomization
}
export function emptyCustomization(): ScenarioCustomization {
  return { titles: {}, buttons: {}, options: {}, photos: {} }
}
export function messageAttachments<T extends { id?: string }>(items: readonly T[], scenario?: ScenarioCustomization): T[] {
  const elsewhere = new Set([...Object.values(scenario?.photos ?? {}), ...(scenario?.pages ?? []).map(page => page.photo_id)])
  return items.filter(item => !item.id || !elsewhere.has(item.id))
}
export function extraPagePhoto(page: ExtraPage | undefined, items: readonly LocalMedia[]): LocalMedia | undefined {
  return page?.photo_id ? items.find(item => item.kind === 'image' && item.id === page.photo_id) : undefined
}
export function keepPagePhotos(pages: ExtraPage[] | undefined, ids: readonly string[]): ExtraPage[] | undefined {
  return pages?.map(page => page.photo_id && !ids.includes(page.photo_id) ? { title: page.title, message: page.message } : page)
}
export function normalizeCustomization(value: ScenarioCustomization, images: string[]): ScenarioCustomization {
  const result = emptyCustomization()
  const pages = visibleExtraPages(keepPagePhotos(value.pages, images))
  if (pages.length) result.pages = pages
  if (value.meeting) result.meeting = { owners: { ...value.meeting.owners }, values: collectAnswers(choiceFields.map(field => field.id).filter(key => value.meeting?.owners[key] === 'author'), value.meeting.values), location: value.meeting.owners.place === 'author' ? value.meeting.location ?? null : null, ...(value.meeting.negotiate ? { negotiate: true } : {}), ...((!value.meeting.owners.date || value.meeting.owners.date === 'recipient') && value.meeting.date_options?.length ? { date_options: [...new Set(value.meeting.date_options.filter(Boolean))] } : {}), ...((!value.meeting.owners.time || value.meeting.owners.time === 'recipient') && value.meeting.time_options?.length ? { time_options: [...new Set(value.meeting.time_options.filter(Boolean))] } : {}) }
  if (value.gift) result.gift = { kind: value.gift.kind, surprise: value.gift.surprise.trim(), handover: value.gift.handover.trim() }
  if (value.opening) result.opening = { ...value.opening, effect: value.opening.effect ?? 'confetti' }
  for (const [key, text] of Object.entries(value.titles)) if (text?.trim()) result.titles[key as RecipientStep] = text.trim()
  for (const [key, text] of Object.entries(value.buttons)) if (text?.trim()) result.buttons[key as FlowEvent] = text.trim()
  for (const [key, options] of Object.entries(value.options)) {
    const clean = (options ?? []).map(text => text.trim()).filter(Boolean)
      .filter((text, index, list) => list.findIndex(item => item.toLowerCase() === text.toLowerCase()) === index)
    if (clean.length || value.meeting) result.options[key as OptionField] = clean
  }
  if (value.media_layout) result.media_layout = { ...value.media_layout }
  for (const [key, id] of Object.entries(value.photos)) if (id && images.includes(id)) result.photos[key as RecipientStep] = id
  return result
}
export const stageLabels: Record<RecipientStep, string> = { opening: 'Открытие', message: 'Послание', decision: 'Приглашение', preferences: 'Выбор деталей', accepted: 'Согласие', declined: 'Отказ', finished: 'Завершение', gift: 'Сюрприз', wish: 'Пожелание' }
export const buttonLabels: Record<FlowEvent, string> = { open: 'Открыть', continue: 'Продолжить', accept: 'Да, с удовольствием', decline: 'Нет', finish: 'Готово', reveal: 'Открыть сюрприз' }


export const choiceFields: readonly { id: ChoiceKey, label: string, type: 'date' | 'time' | 'text', placeholder: string }[] = [
  { id: 'date', label: 'Дата', type: 'date', placeholder: '' },
  { id: 'time', label: 'Время', type: 'time', placeholder: '' },
  { id: 'place', label: 'Место', type: 'text', placeholder: 'Где встретимся?' },
  { id: 'food', label: 'Еда', type: 'text', placeholder: 'Что хочется попробовать?' },
  { id: 'drinks', label: 'Напитки', type: 'text', placeholder: 'Что будем пить?' },
  { id: 'activity', label: 'Занятие', type: 'text', placeholder: 'Чем займёмся?' },
]

export function transition(step: RecipientStep, event: FlowEvent, settings: ScenarioSettings): RecipientStep {
  if (step === 'opening' && event === 'open') return 'message'
  if (step === 'message' && event === 'continue') return settings.mode === 'invitation' ? 'decision' : settings.scenario?.gift ? 'gift' : 'finished'
  if (step === 'gift' && event === 'reveal') return 'wish'
  if (step === 'wish' && event === 'finish') return 'finished'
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

export type ChoiceOwner = 'author' | 'recipient' | 'omitted'
export interface MeetingPlan {
  negotiate?: boolean
  date_options?: string[]
  time_options?: string[]
  owners: Partial<Record<ChoiceKey, ChoiceOwner>>
  values: RecipientAnswer
  location?: import('../types/invitations').MeetingLocation | null
}
export function defaultMeetingPlan(): MeetingPlan { return { owners: {}, values: {}, location: null } }
export const meetingOptions: Record<OptionField, string[]> = {
  place: ['Кафе', 'Ресторан', 'Парк', 'Кинотеатр', 'Дома'],
  food: ['Пицца', 'Бургеры', 'Роллы', 'Паста', 'Стейки', 'Десерты', 'Рамен', 'Хачапури', 'Тако', 'Салаты', 'Мороженое', 'Блины'],
  drinks: ['Кофе', 'Чай', 'Лимонад', 'Сок', 'Коктейли', 'Вода', 'Матча', 'Какао', 'Молочный коктейль', 'Смузи'],
  activity: ['Кино', 'Боулинг', 'Бильярд', 'Прогулка', 'Караоке', 'Квест', 'Пикник', 'Музей', 'Настольные игры', 'Каток', 'Концерт', 'Мастер-класс', 'Парк аттракционов', 'Ужин вдвоём'],
}
export const MAX_MEETING_OPTIONS = 30
export function defaultMeetingOptions(): ScenarioCustomization['options'] {
  return { place: [...meetingOptions.place], food: [...meetingOptions.food], drinks: [...meetingOptions.drinks], activity: [...meetingOptions.activity] }
}
export function meetingPlanError(plan?: MeetingPlan | null): string {
  if (!plan) return ''
  if (plan.negotiate && (['date', 'time', 'place'] as const).every(field => plan.owners[field] === 'omitted')) return 'Выбери хотя бы один пункт для согласования встречи.'
  for (const options of [plan.date_options, plan.time_options]) {
    const values = options?.filter(Boolean) ?? []
    if (new Set(values).size !== values.length) return 'Удали повторяющиеся варианты даты или времени.'
  }
  for (const field of choiceFields) {
    if (plan.owners[field.id] !== 'author') continue
    if (!plan.values[field.id]?.trim() && !(field.id === 'place' && plan.location)) return 'Заполни свой выбор: ' + field.label.toLowerCase() + '.'
  }
  return ''
}
export function meetingAnswers(plan: MeetingPlan | null | undefined, answers: RecipientAnswer): RecipientAnswer {
  const result = { ...answers }
  if (plan) for (const field of choiceFields) {
    if (plan.owners[field.id] === 'omitted') result[field.id] = undefined
    if (plan.owners[field.id] === 'author') result[field.id] = plan.values[field.id]
  }
  return collectAnswers(choiceFields.map(field => field.id), result)
}

export type GiftKind = 'birthday' | 'winter' | 'spring' | 'defender' | 'valentine'
export interface GiftPlan { kind: GiftKind, surprise: string, handover: string }
export interface GiftReply { choice: string, note: string }
export const giftKinds = new Map<string, GiftKind>([['birthday', 'birthday'], ['new-year', 'winter'], ['spring', 'spring'], ['february-23', 'defender'], ['valentine', 'valentine']])
export const giftProfiles = {
  birthday: { heading: 'Подарок на день рождения', question: 'Какой подарок тебя порадует?', choices: ['Впечатление', 'Книга', 'Что-то для хобби', 'Сюрприз на твой выбор'] },
  winter: { heading: 'Сюрприз под ёлкой', question: 'Что добавит новогоднего настроения?', choices: ['Зимняя прогулка', 'Вечер с какао', 'Подарок под ёлкой', 'Новогодний сюрприз'] },
  defender: { heading: 'Сюрприз к 23 Февраля', question: 'Что тебя порадует?', choices: ['Впечатление', 'Подарок для хобби', 'Вечер вдвоём', 'Сюрприз на твой выбор'] },
  valentine: { heading: 'Романтический сюрприз', question: 'Что тебе хотелось бы?', choices: ['Ужин вдвоём', 'Прогулка', 'Любимый десерт', 'Сюрприз на твой выбор'] },
  spring: { heading: 'Весенний сюрприз', question: 'Что тебя порадует 8 Марта?', choices: ['Букет', 'Любимый десерт', 'Прогулка вдвоём', 'Сюрприз на твой выбор'] },
} satisfies Record<GiftKind, { heading: string, question: string, choices: string[] }>
