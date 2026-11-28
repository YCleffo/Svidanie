export interface FrontendHealth {
  readonly status: 'ok'
  readonly service: 'frontend'
}

export function frontendHealth(): FrontendHealth {
  return { status: 'ok', service: 'frontend' }
}
