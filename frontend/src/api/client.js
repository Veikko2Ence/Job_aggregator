const baseUrl = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export async function getJson(path, params = {}) {
  const query = new URLSearchParams(params).toString()
  const response = await fetch(baseUrl + path + (query ? '?' + query : ''), {
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return response.json()
}
