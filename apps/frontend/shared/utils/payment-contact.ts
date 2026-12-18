export function paymentContactProblem(value: string) {
  const contact = value.trim()
  if (!contact) return 'Укажите email или телефон для фискального чека.'
  if (contact.includes('@')) {
    return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(contact) ? '' : 'Некорректный email.'
  }
  return /^\+?[0-9\s()-]{10,20}$/.test(contact) ? '' : 'Некорректный телефон.'
}