export function futureIsoDate(daysAhead = 30): string {
  const target = new Date(Date.now() + daysAhead * 86_400_000)
  return target.toISOString().slice(0, 10)
}

export function futureIsoTimestamp(daysAhead = 30): string {
  return `${futureIsoDate(daysAhead)}T00:00:00Z`
}
