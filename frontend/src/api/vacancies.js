import { getJson } from './client'

export function getVacancies(page = 1) {
  return getJson('/api/vacancies', { page, page_size: 20 })
}
