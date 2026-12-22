import test from 'node:test'
import assert from 'node:assert/strict'
import { profileQuery, searchEntry } from '../src/api/search.js'

test('М12 — история сохраняет текст, фильтры и сортировку без пагинации', () => {
  const criteria = { q: 'Python', city: 'Москва', sort: 'salary', page: 2, page_size: 10 }
  assert.deepEqual(searchEntry(criteria), { q: 'Python', filters: { city: 'Москва' }, sort: 'salary' })
})

test('С5 — критерии поиска из профиля исключают личные данные и повторные слова', () => {
  const profile = {
    display_name: 'Тест', desired_position: 'Python-разработчик', keywords: 'Python',
    country: 'Россия', region: 'Республика Карелия', city: 'Петрозаводск',
    preferred_work_format: 'Удалённо', skills: ['Python', 'SQL'], notification_enabled: true
  }
  assert.deepEqual(profileQuery(profile), {
    q: 'Python-разработчик Python SQL', country: 'Россия', region: 'Республика Карелия',
    city: 'Петрозаводск', work_format: 'Удалённо'
  })
})
