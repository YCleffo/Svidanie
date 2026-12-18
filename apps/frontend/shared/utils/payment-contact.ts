export function paymentContactProblem(value: string) {
  const contact = value.trim()
  if (!contact) return 'Укажите email для чека.'
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(contact) ? '' : 'Некорректный email.'
}