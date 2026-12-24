// Run from repository root on the disposable C7 stack before browser_seed.
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const { chromium } = require('playwright')

async function testCatalog() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined })
  try {
    const p = await browser.newPage({ baseURL: 'http://localhost:15189', locale: 'ru-RU' })
    p.setDefaultTimeout(6000)
    const field = name => p.getByLabel(name, { exact: true })
    const button = name => p.getByRole('button', { name, exact: true }).click()
    const titles = ['', 'Python-разработчик', 'Аналитик', 'Инженер', 'Дизайнер']
    async function check(action, ...order) {
      const loaded = p.waitForResponse(r => new URL(r.url()).pathname === '/api/vacancies')
      await action()
      const response = await loaded
      assert.equal(response.status(), 200)
      const expected = order.map(k => titles[k])
      assert.deepEqual((await response.json()).items.map(v => v.title), expected)
      await p.waitForFunction(t => JSON.stringify([...document.querySelectorAll('.job h2')]
        .map(n => n.innerText.trim())) === JSON.stringify(t), expected)
      if (!order.length) await p.getByText('Вакансии не найдены').waitFor()
    }
    const salary = async (min, max) => {
      await field('Зарплата от').fill(String(min))
      await field('Зарплата до').fill(String(max))
    }
    const apply = () => button('Применить фильтры')
    const reset = () => button('Сбросить')
    const sort = value => field('Сортировка').selectOption(value)
    const search = async text => {
      await field('Поиск вакансий').fill(text)
      await button('Найти')
    }
    await check(() => p.goto('/'), 2, 1, 3, 4)
    for (const [label, value] of Object.entries({
      'Город': 'Петрозаводск', 'Регион': 'Республика Карелия', 'Формат работы': 'Удалённо',
      'Тип занятости': 'Полная', 'Опыт работы': '1_to_3_years'
    })) await p.getByLabel(label).selectOption(value)
    await salary(130000, 150000)
    await check(apply, 1)
    await check(reset, 2, 1, 3, 4)
    assert.equal(new URL(p.url()).search, '')
    assert(await p.locator('.filters input,.filters select').evaluateAll(elements => elements.every(e =>
      e.tagName === 'SELECT' ? e.selectedIndex === 0 : e.value === '')))
    console.log('А15 OK')
    await salary(160000, 180000)
    await check(apply, 2, 1)
    await salary(170000, 175000)
    await check(apply)
    await salary(175000, 170000)
    await apply()
    await p.locator('.filters [role=alert]').waitFor()
    await check(reset, 2, 1, 3, 4)
    console.log('А16 OK')
    for (const order of ['salary', 'date']) {
      await check(() => sort(order), 2, 1, 3, 4)
      await check(() => field('На странице').selectOption('2'), 2, 1)
      await check(() => button('Далее →'), 3, 4)
      await check(() => field('На странице').selectOption('20'), 2, 1, 3, 4)
    }
    console.log('А21 OK')
    execFileSync('docker', ['compose', '-p', 'jobagg-browser', 'exec', '-T', '-e', 'JOBAGG_QA=1',
      'backend', 'python', '-m', 'tests.catalog_seed', 'promote'])
    await check(() => p.reload(), 3, 2, 1, 4)
    await check(() => sort('salary'), 2, 1, 3, 4)
    await field('Поиск вакансий').fill('Python')
    await check(() => sort('relevance'), 1, 2, 3)
    await field('Поиск вакансий').fill('')
    await check(() => sort('experience'), 2, 1, 3, 4)
    console.log('А22 OK')
    await check(() => search('PYTHON sql'), 1)
    await check(() => search('Python бухгалтер'))
    await check(() => search('Python Lab'), 3)
    await check(() => search('Python'), 2, 1, 3)
    console.log('М10 OK')
  } finally { await browser.close() }
}
testCatalog().catch(e => { console.error(e); process.exitCode = 1 })
