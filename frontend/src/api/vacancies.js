import { getJson } from './client'

export const getVacancies = params => getJson('/api/vacancies', params)
export const getFilters = () => getJson('/api/vacancies/filters')
export const getVacancy = id => getJson('/api/vacancies/' + encodeURIComponent(id))

const number = new Intl.NumberFormat('ru-RU')
export function salary(v) {
  const {salary_min: min, salary_max: max, salary_currency: currency} = v
  if (min == null && max == null) return 'Зарплата не указана'
  const range = min != null && max != null
    ? (min === max ? number.format(min) : number.format(min) + '–' + number.format(max))
    : min != null ? 'от ' + number.format(min) : 'до ' + number.format(max)
  return [range, ['RUR','RUB'].includes(currency) ? '₽' : currency].filter(Boolean).join(' ')
}
export function experience(value) {
  if (!value) return ''
  if (!/^\d+$/.test(value)) return value
  return Number(value) === 0 ? 'Без опыта' : 'Опыт от ' + value + ' г.'
}
export const dateLabel = value => value ? new Date(value + 'T12:00:00').toLocaleDateString('ru-RU') : ''
