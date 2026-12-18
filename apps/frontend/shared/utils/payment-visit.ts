const KEY = 'loventa:payment-visit:v1'

export function markPaymentVisit(orderId: string) {
  try {
    const visits = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Record<string, number>
    visits[orderId] = Date.now()
    localStorage.setItem(KEY, JSON.stringify(visits))
  } catch {
    // Хранилище недоступно: проверка оплаты останется скрытой, это безопасно.
  }
}

export function hasPaymentVisit(orderId: string) {
  try {
    const visits = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Record<string, number>
    return typeof visits[orderId] === 'number'
  } catch {
    return false
  }
}