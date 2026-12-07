export type ShareKind = 'date' | 'birthday' | 'spring' | 'winter' | 'defender' | 'valentine' | 'surprise'

export const invitationShare = {
  date: { title: 'Тебя зовут на свидание!', description: 'Маленькое приглашение на большую историю. Открой и узнай, что тебя ждёт.', lead: 'У меня к тебе предложение 💌', cta: 'Тык сюда — там кое-что для тебя', image: 'invite-date' },
  birthday: { title: 'Для тебя праздничный сюрприз!', description: 'Внутри — немного праздничного настроения. Открывай скорее!', lead: 'Для тебя маленький праздничный сюрприз 🎁', cta: 'Тык сюда — открывай!', image: 'invite-birthday' },
  spring: { title: 'Для тебя немного весны!', description: 'Тёплые слова и весенний сюрприз ждут внутри.', lead: 'Для тебя немного весны 🌷', cta: 'Тык сюда — открывай!', image: 'invite-spring' },
  defender: { title: 'Для тебя праздничный сюрприз!', description: 'Личное поздравление ждёт внутри.', lead: 'Для тебя праздничный сюрприз ⭐', cta: 'Тык сюда — открывай!', image: 'invite-defender' },
  valentine: { title: 'Для тебя маленькая валентинка!', description: 'Тёплые слова ждут внутри.', lead: 'Для тебя маленькая валентинка 💌', cta: 'Тык сюда — открывай!', image: 'invite-valentine' },
  winter: { title: 'Тебя ждёт новогоднее чудо!', description: 'Загляни внутрь — там немного праздничного волшебства.', lead: 'Для тебя немного новогоднего волшебства ✨', cta: 'Тык сюда — открывай!', image: 'invite-winter' },
  surprise: { title: 'Псс… это для тебя!', description: 'Кто-то приготовил для тебя маленький сюрприз. Открой, когда будешь готов.', lead: 'Псс… тут кое-что для тебя 💌', cta: 'Тык сюда — это тебе!', image: 'invite-surprise' },
} as const satisfies Record<ShareKind, { title: string, description: string, lead: string, cta: string, image: string }>

export function isShareKind(value: unknown): value is ShareKind {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(invitationShare, value)
}
export function shareKind(category: string, protectedCard = false): ShareKind {
  if (protectedCard) return 'surprise'
  return category === 'meeting' ? 'date' : category === 'birthday' ? 'birthday' : category === 'spring' ? 'spring' : category === 'new-year' ? 'winter' : category === 'february-23' ? 'defender' : category === 'valentine' ? 'valentine' : 'surprise'
}
export function shareText(kind: ShareKind, url: string, text: string = invitationShare[kind].lead, brand = 'Lovrenta'): string {
  return [text.trim(), brand + ': ' + url].filter(Boolean).join('\n\n')
}
export function shareHtml(kind: ShareKind, url: string, text: string = invitationShare[kind].lead, brand = 'Lovrenta'): string {
  const esc = (value: string) => value.replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]!)
  const safe = new URL(url)
  if (!['https:', 'http:'].includes(safe.protocol)) throw new Error('Invalid share URL')
  return (text.trim() ? '<p>' + esc(text.trim()).replace(/\n/g, '<br>') + '</p>' : '') + '<p><a href="' + esc(safe.href) + '">' + esc(brand) + '</a></p>'
}
