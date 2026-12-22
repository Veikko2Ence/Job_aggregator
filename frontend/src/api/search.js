export const sortLabels = {
  date: 'Сначала новые', salary: 'По зарплате', relevance: 'По релевантности', experience: 'По опыту'
}
export const filterLabels = {
  country: 'Страна', region: 'Регион', city: 'Город', work_format: 'Формат работы',
  employment_type: 'Тип занятости', experience: 'Опыт работы', salary_min: 'Зарплата от', salary_max: 'Зарплата до'
}

export function searchEntry(params) {
  const filters = Object.fromEntries(Object.keys(filterLabels)
    .filter(key => String(params[key] ?? '').trim()).map(key => [key, params[key]]))
  return { q: params.q?.trim() || '', filters, sort: params.sort || 'date' }
}

export function profileQuery(profile) {
  const words = [profile.desired_position, profile.keywords, ...profile.skills]
    .join(' ').split(/[,;\s]+/).filter(Boolean)
  const q = [...new Set(words)].join(' ').slice(0, 500)
  const {country, region, city, preferred_work_format: work_format} = profile
  return Object.fromEntries(Object.entries({ q, country, region, city, work_format }).filter(([,v]) => v))
}
