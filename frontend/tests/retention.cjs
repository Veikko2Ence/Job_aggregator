// From the repository root, use a dedicated disposable stack (no worker):
// DB_PORT=13391 WEB_PORT=15191 API_PORT=18091 docker compose -p jobagg-retention up -d --build --wait backend frontend
// node frontend/tests/retention.cjs
// docker compose -p jobagg-retention down -v
const { chromium } = require('playwright')
const { randomUUID } = require('node:crypto')
const { execFileSync } = require('node:child_process')
const assert = require('node:assert/strict')
const prefix = randomUUID()
const baseURL = 'http://localhost:15191'

function qa(...args) {
  return execFileSync('docker', ['compose', '-p', 'jobagg-retention', 'exec', '-T',
    '-e', 'JOBAGG_QA=1', '-e', 'PYTHONPATH=/app', 'backend', 'python', ...args], {encoding:'utf8'})
}
const fixture = (action, arg=0) => qa('tests/retention_fixture.py', String(action), prefix, String(arg))

async function account(browser, role) {
  const page = await browser.newPage({baseURL, timezoneId:'Europe/Moscow'})
  page.setDefaultTimeout(6000)
  const email = role + prefix + '@example.org'
  const password = randomUUID()
  const res = await page.request.post('/api/auth/register', {
    data:{email,password,password_confirmation:password,accepted_terms:true}
  })
  assert.equal(res.status(),201)
  if (role === 'admin') qa('-m','app.services.grant_admin',email)
  return [page,(await res.json()).id]
}

async function main() {
  const browser = await chromium.launch({executablePath:process.env.CHROME || undefined})
  try {
    const [admin] = await account(browser,'admin')
    const [user,uid] = await account(browser,'applicant')
    const ids = JSON.parse(fixture('seed'))
    const retained = ['mixed','manual','outage']
    for (const week of [0,1]) {
      const expected = week ? retained : [...retained,'В6']
      const actual = JSON.parse(fixture('weekly',week))
      assert.deepEqual(actual.sort(),expected.map(name=>ids[name]).sort())
      await admin.goto('/admin/vacancies')
      await admin.locator('article strong').first().waitFor()
      await admin.getByLabel('Поиск по названию').fill(prefix)
      await admin.getByRole('button',{name:'Найти'}).click()
      await admin.waitForFunction(count=>document.querySelectorAll('article strong').length===count,expected.length)
      assert.deepEqual((await admin.locator('article strong').allTextContents()).sort(),
        expected.map(name=>prefix+' '+name).sort())
      await user.goto('/?q='+prefix)
      await user.getByText('Найдено вакансий: 3').waitFor()
      assert.deepEqual((await user.locator('.job h2').allTextContents()).sort(),
        retained.map(name=>prefix+' '+name).sort())
      for (const name of week ? ['В5','В6'] : ['В5']) {
        await user.goto('/vacancies/'+ids[name])
        await user.getByText('Вакансия недоступна.').waitFor()
      }
      console.log('А23, А24: неделя',week,'в базе и панели',expected,'в каталоге',retained)
    }
    const saved = await user.request.put('/api/profile',{data:{
      desired_position:'Python '+prefix,notification_enabled:true
    }})
    assert.equal(saved.status(),200)
    for (const [stage,time] of ['23:50','23:55','23:59','00:00'].entries()) {
      fixture(stage,uid)
      const badge = user.waitForResponse(r=>r.url().endsWith('/api/notifications?page_size=1'))
      await user.goto('/notifications')
      const expected = stage===3 ? ['В2','В1'] : ['В1']
      await user.locator('.notice h2').nth(expected.length-1).waitFor()
      assert.deepEqual(await user.locator('.notice h2').allTextContents(),
        expected.map(label=>'Новая вакансия: Python '+prefix+label))
      const unread = stage===1 || stage===2 ? 0 : 1
      assert.equal((await (await badge).json()).unread_count,unread)
      await user.locator('.count').waitFor({state:unread ? 'visible' : 'hidden'})
      if (unread) assert.equal(await user.locator('.count').textContent(),'1')
      assert.equal(await user.locator('.notice.unread').count(),unread)
      if (!stage) {
        await user.getByRole('button',{name:'Отметить прочитанным'}).click()
        await user.locator('.count').waitFor({state:'hidden'})
      }
      console.log('А26:',time,'МСК',expected)
    }
  } finally { await browser.close() }
}
main().catch(e=>{console.error(e);process.exitCode=1})
