import { expect, test } from '@playwright/test'
test('proxy and API are healthy', async ({ request }) => {
  expect((await request.get('/healthz')).ok()).toBeTruthy()
  expect((await request.get('/api/ready')).ok()).toBeTruthy()
  expect((await request.get('/')).ok()).toBeTruthy()
})
