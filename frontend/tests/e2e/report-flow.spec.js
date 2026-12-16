import { expect, test } from '@playwright/test'

const categories = [
  { id: 'suspicious_email_or_message', title: 'Suspicious email or message', guidance: /do not click unfamiliar links/i, destination: 'IT Support' },
  { id: 'lost_or_stolen_device', title: 'Lost or stolen device', guidance: /report the missing device promptly/i, destination: 'IT Support' },
  { id: 'suspicious_account_activity', title: 'Suspicious account activity', guidance: /do not approve an authentication request/i, destination: 'IT Support' },
  { id: 'accidental_information_disclosure', title: 'Accidental information disclosure', guidance: /stop any further sharing/i, destination: 'Information Security Contact' },
  { id: 'suspicious_computer_behaviour', title: 'Suspicious computer behaviour', guidance: /stop interacting with suspicious content/i, destination: 'IT Support' },
  { id: 'other_or_unsure', title: 'Other or unsure', guidance: /it is acceptable not to know what caused it/i, destination: 'Information Security Contact' },
]

for (const category of categories) {
  test(`${category.id}: guidance, review, persistence receipt and routing`, async ({ page }) => {
    await page.goto('/')
    await page.getByRole('button', { name: 'Start reporting' }).click()
    await page.getByRole('radio', { name: new RegExp(category.title, 'i') }).click()
    await page.getByRole('button', { name: 'Continue' }).click()
    await expect(page.getByRole('heading', { name: category.title })).toBeVisible()
    await expect(page.getByText(category.guidance)).toBeVisible()
    await page.getByRole('button', { name: 'Prepare a report' }).click()
    await page.getByLabel(/what happened/i).fill(`Fictional test report for ${category.id}.`)
    await page.getByRole('button', { name: 'Review report' }).click()
    await expect(page.getByText(category.title, { exact: true })).toBeVisible()
    await expect(page.getByText(category.destination, { exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Save report' }).click()
    await expect(page.getByRole('heading', { name: 'Your report was saved' })).toBeVisible()
    await expect(page.getByText(category.destination, { exact: true })).toBeVisible()
    await expect(page.getByText(/stored locally/i)).toBeVisible()
  })
}

test('focus order, keyboard navigation and responsive layout at mobile, tablet and desktop widths', async ({ page }) => {
  for (const width of [320, 768, 1280]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/')
    await expect(page.locator('body')).toHaveJSProperty('scrollWidth', width)
    await page.keyboard.press('Tab')
    await expect(page.getByRole('button', { name: 'Start reporting' })).toBeFocused()
    await page.keyboard.press('Enter')
    await expect(page.getByRole('heading', { name: 'What happened?' })).toBeFocused()
    await expect(page.getByRole('navigation', { name: 'Reporting steps' })).toBeVisible()
  }
})

test('renders untrusted report markup as text, not executable HTML', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Start reporting' }).click()
  await page.getByRole('radio', { name: /suspicious email or message/i }).click()
  await page.getByRole('button', { name: 'Continue' }).click()
  await page.getByRole('button', { name: 'Prepare a report' }).click()
  await page.getByLabel(/what happened/i).fill('<img src=x onerror=alert(1)> fictional text')
  await page.getByRole('button', { name: 'Review report' }).click()
  await expect(page.locator('.review-list img')).toHaveCount(0)
  await expect(page.locator('.review-list')).toContainText('<img src=x onerror=alert(1)> fictional text')
})

test('category API failure presents retry guidance without exposing a broken flow', async ({ page }) => {
  await page.route('**/api/v1/incident-types', (route) => route.abort())
  await page.goto('/')
  await page.getByRole('button', { name: 'Start reporting' }).click()
  await expect(page.getByRole('alert')).toContainText('Incident guidance could not be loaded')
  await expect(page.getByRole('button', { name: 'Continue' })).toBeDisabled()
  await expect(page.getByRole('button', { name: 'Try again' })).toBeVisible()
})

test('serves same-origin security headers and keeps API documentation unavailable', async ({ page, request }) => {
  const response = await page.goto('/')
  expect(response.headers()['content-security-policy']).toContain("default-src 'self'")
  expect(response.headers()['x-content-type-options']).toBe('nosniff')
  expect(response.headers()['x-frame-options']).toBe('DENY')
  expect(response.headers()['server']).toBeUndefined()
  const healthResponse = await request.get('/api/v1/health')
  expect(healthResponse.status()).toBe(200)
  expect(healthResponse.headers()['content-security-policy']).toContain("default-src 'self'")
  for (const path of ['/docs', '/redoc', '/openapi.json']) {
    const docsRoute = await request.get(path)
    expect(docsRoute.status()).toBe(path === '/openapi.json' ? 404 : 200)
    expect(docsRoute.headers()['content-type']).toContain(path === '/openapi.json' ? 'application/json' : 'text/html')
    if (path === '/openapi.json') {
      expect(await docsRoute.json()).toEqual({ detail: 'Not Found' })
    } else {
      expect(await docsRoute.text()).toContain('<div id="root"></div>')
    }
  }
})

test('combined server rejects request bodies above the configured limit', async ({ request }) => {
  const response = await request.post('/api/v1/reports', {
    headers: { 'Content-Type': 'application/json' },
    data: JSON.stringify({ incident_type: 'other_or_unsure', description: 'x'.repeat(40000) }),
  })
  expect(response.status()).toBe(413)
  expect(response.headers()['content-security-policy']).toContain("default-src 'self'")
})

test('combined server returns the SPA for UI routes but keeps unknown API routes as JSON 404', async ({ page, request }) => {
  const response = await page.goto('/reports/review')
  expect(response.status()).toBe(200)
  await expect(page.getByRole('button', { name: 'Start reporting' })).toBeVisible()
  const scriptPath = (await page.locator('script[type="module"]').getAttribute('src'))
  expect(scriptPath).toBeTruthy()
  expect((await request.get(scriptPath)).status()).toBe(200)

  const unknownApi = await request.get('/api/v1/not-a-real-endpoint')
  expect(unknownApi.status()).toBe(404)
  expect(unknownApi.headers()['content-type']).toContain('application/json')
  expect(unknownApi.headers()['x-content-type-options']).toBe('nosniff')
  expect(await unknownApi.json()).toEqual({ detail: 'Not Found' })
})

test('failed submission stays on review and never shows a success receipt', async ({ page }) => {
  await page.route('**/api/v1/reports', (route) => route.fulfill({
    status: 503,
    contentType: 'application/json',
    body: JSON.stringify({ detail: 'The report could not be saved. It has not been submitted; please try again.' }),
  }))
  await page.goto('/')
  await page.getByRole('button', { name: 'Start reporting' }).click()
  await page.getByRole('radio', { name: /suspicious email or message/i }).click()
  await page.getByRole('button', { name: 'Continue' }).click()
  await page.getByRole('button', { name: 'Prepare a report' }).click()
  await page.getByLabel(/what happened/i).fill('Fictional failed-submission check.')
  await page.getByRole('button', { name: 'Review report' }).click()
  await page.getByRole('button', { name: 'Save report' }).click()
  await expect(page.getByRole('alert')).toContainText('It has not been submitted')
  await expect(page.getByRole('heading', { name: 'Review your report' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Your report was saved' })).toHaveCount(0)
})
