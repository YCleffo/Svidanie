import { describe, expect, it } from 'vitest'
import { setupDestination } from '../shared/types/installation'

describe('installation navigation', () => {
  it('blocks public routes and redirects admin pages to the wizard', () => {
    for (const path of ['/', '/constructor', '/account', '/invite/example', '/legal/offer', '/support']) {
      expect(setupDestination(path)).toBe('/setup')
    }
    for (const path of ['/admin', '/admin/payments', '/admin/orders', '/admin/finance', '/admin/profile']) {
      expect(setupDestination(path)).toBe('/admin/setup')
    }
  })
  it('allows only the setup, login and legal editing routes', () => {
    for (const path of ['/setup', '/admin/login', '/admin/setup/', '/admin/legal']) {
      expect(setupDestination(path)).toBeUndefined()
    }
  })
})
