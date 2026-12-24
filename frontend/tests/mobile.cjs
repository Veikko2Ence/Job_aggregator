// Д01, Д02, А07 and А17. Run after browser_seed.py on an isolated QA stack.
const { chromium, devices } = require('playwright')
const { randomUUID } = require('node:crypto')
const assert = require('node:assert/strict')
const port = process.env.JOBAGG_MOBILE_QA ? 15192 : 15189
const baseURL = 'http://localhost:' + port

async function run(browser, mobile) {
  const options = mobile ? devices['Pixel 7'] : { viewport: { width: 1440, height: 940 } }
  const ctx = await browser.newContext({ ...options, baseURL, locale: 'ru-RU' })
  const p = await ctx.newPage()
  p.setDefaultTimeout(6000)
  const email = randomUUID() + '@example.org'
  const password = randomUUID()
  const response = await ctx.request.post('/api/auth/register', {
    data: { email, password, password_confirmation: password, accepted_terms: true }
  })
  assert.equal(response.status(), 201)
  assert.equal((await ctx.request.post('/api/auth/logout')).status(), 204)
  const click = locator => mobile ? locator.tap() : locator.click()
  const text = value => p.getByText(value, { exact: true }).first().waitFor()
  const fit = async () => assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), p.url())
  const card = p.locator('.job').filter({ hasText: 'Север' })
  async function filter() {
    await p.getByLabel('Город').selectOption({ label: 'Петрозаводск' })
    await click(p.getByRole('button', { name: 'Применить фильтры' }))
    await text('Найдено вакансий: 2')
    await fit()
    await click(card.locator('.details-link'))
    await text('Разработка сервисов на FastAPI')
    await text('Python SQL')
    assert.deepEqual((await p.locator('.detail-copy .tag').allTextContents()).sort(), ['Python','SQL'])
    await p.getByText('hr@example.org').waitFor()
    await fit()
  }

  await p.goto('/')
  assert.equal(await p.locator('html').getAttribute('lang'), 'ru')
  for (const label of ['Каталог вакансий','Регистрация','Войти','Найти','Фильтры','Сбросить']) await text(label)
  const blank = p.locator('.job').filter({ hasText: 'Специалист 3 Дизайнер' })
  assert.equal(await blank.locator('.job-side strong').innerText(), 'Зарплата не указана')
  await click(blank.locator('.details-link'))
  await text('Контакты не указаны.')
  await p.goto('/')
  await filter()
  await click(p.locator('.save-detail a'))
  await p.fill('input[type=email]', email)
  await p.fill('input[type=password]', 'invalid-password')
  await click(p.locator('.register-submit'))
  await text('Неверная почта или пароль.')
  await fit()
  await p.fill('input[type=password]', password)
  await click(p.locator('.register-submit'))
  await p.locator('.account summary').waitFor()
  await filter()
  await click(p.locator('.favorite-button'))
  await text('В избранном')
  await fit()
  for (const label of ['Избранное','История поиска','Уведомления']) await text(label)
  await click(p.locator('.account summary'))
  await text('Профиль')
  await text('Выйти')
  await click(p.locator('.account summary'))
  await click(p.locator('a[href="/favorites"]'))
  await card.locator('.favorite-button.saved').waitFor()
  await fit()
  await p.goto('/admin/vacancies')
  await p.locator('.account').waitFor()
  await text('Раздел доступен администраторам.')
  await p.goto('/')
  await p.fill('[aria-label="Зарплата от"]','999')
  await p.fill('[aria-label="Зарплата до"]','1')
  await click(p.getByRole('button', { name: 'Применить фильтры' }))
  await text('Зарплата «от» должна быть меньше или равна зарплате «до».')
  await click(p.locator('.filters .reset'))
  await p.fill('input[type=search]',randomUUID())
  await click(p.locator('.search-row button'))
  await p.getByText('Вакансии не найдены.').waitFor()
  await fit()
  console.log('Д01, Д02, А07, А17 — компоненты JobAgg OK', options.viewport, mobile ? 'Pixel 7 emulation' : 'Desktop')
  await ctx.close()
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined })
  try {
    await run(browser, false)
    await run(browser, true)
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
