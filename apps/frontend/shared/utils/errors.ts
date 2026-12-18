export function problemText(detail: unknown) {
  if (typeof detail === 'string') return detail
  if (!Array.isArray(detail)) return ''
  return detail
    .map(row => {
      const issue = row as { loc?: unknown[], msg?: string }
      const field = issue.loc?.filter(part => part !== 'body').join('.') ?? ''
      return [field, issue.msg].filter(Boolean).join(': ')
    })
    .join('; ')
}