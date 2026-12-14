import { ref } from 'vue'

export const user = ref(null)
export async function request(path, body, method = body === undefined ? 'GET' : 'POST') {
  const response = await fetch('/api' + path, body === undefined ? { method } : {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (response.status === 204) return null
  const data = await response.json()
  if (!response.ok) {
    const error = new Error(typeof data.detail === 'string' ? data.detail : 'Проверьте введённые данные.')
    error.status = response.status
    throw error
  }
  return data
}

export async function restoreSession() {
  const response = await fetch('/api/users/me')
  if (response.ok) user.value = await response.json()
}
