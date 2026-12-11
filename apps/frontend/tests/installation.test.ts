import { describe, expect, it } from 'vitest'
import { setupDestination } from '../shared/types/installation'

describe('installation navigation', () => {
  it('blocks public routes and redirects admin pages to the wizard', () => {
    for (const path of ['/', '/constructor', '/account', '/invite/example', '/offer', '/purchase', '/support']) {
      expect(setupDestination(path)).toBe('/setup')
    }
    for (const path of ['/admin', '/admin/orders', '/admin/finance', '/admin/profile']) {
      expect(setupDestination(path)).toBe('/admin/setup')
    }
  })
  it('allows the setup routes required to prepare for public review', () => {
    for (const path of ['/setup', '/admin/login', '/admin/setup/', '/admin/legal', '/admin/executor', '/admin/branding', '/admin/payments']) {
      expect(setupDestination(path)).toBeUndefined()
    }
  })
})
