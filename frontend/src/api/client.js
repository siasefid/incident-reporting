/** Base path is relative so Nginx can proxy requests to the local API. */
const API_BASE = '/api/v1'

export async function getHealth() {
  const response = await fetch(`${API_BASE}/health`)

  if (!response.ok) {
    throw new Error('The local service is unavailable.')
  }

  return response.json()
}

async function request(path, options) {
  let response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    const error = new Error('The local service could not be reached.')
    error.outcomeUnknown = options?.method === 'POST'
    throw error
  }
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = typeof payload.detail === 'string'
      ? payload.detail
      : 'Some report information is invalid. Review the fields and try again.'
    const error = new Error(detail)
    error.status = response.status
    error.detail = payload.detail
    throw error
  }
  return payload
}

export function getIncidentTypes() {
  return request('/incident-types')
}

export function submitReport(report) {
  return request('/reports', { method: 'POST', body: JSON.stringify(report) })
}
