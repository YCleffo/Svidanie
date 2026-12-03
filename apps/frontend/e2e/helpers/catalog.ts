import { expect, type APIRequestContext } from '@playwright/test'
import type { PublicCatalog } from '../../shared/types/catalog'

export async function publishedMeeting(request: APIRequestContext) {
  const response = await request.get('/api/catalog')
  expect(response.ok()).toBe(true)
  const catalog = await response.json() as PublicCatalog
  const template = catalog.templates.find(item => item.id === 'meeting')
  if (!template) throw new Error('Published meeting template is missing')
  return { template_id: template.id, template_version: template.version }
}
