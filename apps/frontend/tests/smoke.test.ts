import { describe, expect, it } from 'vitest'
import { frontendHealth } from '../shared/utils/health'

describe('frontend health contract', () => {
  it('returns the expected public readiness response', () => {
    expect(frontendHealth()).toStrictEqual({ status: 'ok', service: 'frontend' })
  })
})
