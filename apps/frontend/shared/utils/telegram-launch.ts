export function telegramLaunchPath(start: string): string | null {
  if (start === 'create') return '/constructor'
  if (start === 'cards') return '/account'
  if (start === 'referral') return '/partners'
  if (start === 'support' || start === 'paysupport') return '/support'
  if (/^ref_[a-f0-9]{24}$/.test(start)) return '/account?ref=' + start.slice(4)
  if (/^card_[A-Za-z0-9_-]{43}$/.test(start)) return '/invite/' + start.slice(5)
  return null
}
