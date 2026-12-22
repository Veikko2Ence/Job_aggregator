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
  const levels = { no_experience:'Без опыта', '1_to_3_years':'1–3 года', '3_to_6_years':'3–6 лет', '6_plus_years':'6+ лет' }
  if (Object.hasOwn(levels,value)) return levels[value]
  if (!/^\d+$/.test(value)) return value
  return Number(value) === 0 ? 'Без опыта' : 'Опыт от ' + value + ' г.'
}
export const dateLabel = value => value ? new Date(value + 'T12:00:00').toLocaleDateString('ru-RU') : ''
