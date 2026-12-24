// Fresh jobagg-sources stack, DB_PORT=13390 WEB_PORT=15190 API_PORT=18090.
// Start only backend and frontend. Each worker tick is injected from source_cycle.py.
const {chromium} = require('playwright')
const {execFileSync} = require('node:child_process')
const assert = require('node:assert/strict')
const baseURL = 'http://localhost:15190'
const qa = (...args) => execFileSync('docker',['compose','-p','jobagg-sources','exec','-T',
  '-e','JOBAGG_QA=1','backend','python',...args],{stdio:'inherit'})
const tick = name => qa('-m','tests.source_cycle',name)

async function main(){
  const browser = await chromium.launch({executablePath:process.env.CHROME || undefined})
  try {
    const admin = await browser.newContext({baseURL})
    const a = await admin.newPage()
    const guest = await browser.newPage({baseURL})
    a.setDefaultTimeout(5000)
    guest.setDefaultTimeout(5000)
    const email = 'qa-sources@example.org'
    const password = require('node:crypto').randomUUID()
    const result = await admin.request.post('/api/auth/register',{data:{
      email,password,password_confirmation:password,accepted_terms:true
    }})
    assert.equal(result.status(),201,'Use an empty jobagg-sources stack')
    qa('-m','app.services.grant_admin',email)
    await a.goto('/admin')
    const button = (name,root=a) => root.getByRole('button',{name,exact:true}).click()
    for(const id of ['b','c']){
      await button('+ Добавить источник')
      await a.getByLabel('Название площадки').fill('Источник '+id)
      await a.getByLabel('Тип сбора').selectOption('html')
      await a.getByLabel('Адрес API').fill('https://example.org/'+id)
      await button('Сохранить')
    }
    const disabled = a.locator('tbody tr').filter({hasText:'Источник c'})
    await button('Включён',disabled)
    await disabled.getByText('Отключён').waitFor()
    const jobs = async () => (await (await admin.request.get('/api/admin/collection-runs')).json())
    const query = async q => (await (await guest.request.get('/api/vacancies',{params:{q}})).json())
    const catalog = async title => {
      await guest.goto('/')
      await guest.locator('.job').filter({hasText:title}).first().waitFor()
    }
    tick('initial')
    await catalog('Редактор initial')
    assert.equal((await query('Б1')).items[0].salary.min,100000)
    tick('repeat')
    const records = await jobs()
    assert.equal(records.length,2)
    assert.equal(Date.parse(records[0].started_at)-Date.parse(records[1].started_at),86399000)
    for(const job of records){
      assert.equal(job.status,'success')
      assert.equal(job.results.length,2)
    }
    await catalog('Разработчик Б1')
    const card = guest.locator('.job').filter({hasText:'Разработчик Б1'})
    assert.equal(await card.count(),1)
    assert.match(await card.innerText(),/150\s*000/)
    assert.equal((await query('Б1')).items[0].salary.min,150000)
    console.log('А10, А12 OK')
    await a.goto('/admin/runs')
    async function run(name){
      const accepted = a.waitForResponse(r=>r.url().endsWith('/collection-runs') && r.status()===202)
      await button('Запустить сбор')
      await accepted
      tick(name)
      await a.reload()
    }
    const latest = a.locator('tbody tr').first()
    for(const error of ['таймаут','HTTP 503']){
      await run(error)
      await latest.getByText('Частично',{exact:true}).waitFor()
      assert((await latest.innerText()).includes(error))
      await catalog('Редактор '+error)
      await card.waitFor()
    }
    console.log('А11 OK')
    await run('incomplete')
    await latest.getByText(/Отсутствует поле/).waitFor()
    const text = await latest.innerText()
    assert(text.includes('название') && text.includes('ссылка'))
    await catalog('Без оклада')
    assert.equal((await query('Без оклада')).items[0].salary,null)
    assert.match(await guest.locator('.job').filter({hasText:'Без оклада'}).innerText(),/Зарплата не указана/)
    console.log('А13 OK')
    await run('distinct')
    await a.goto('/admin/vacancies')
    const matches = a.locator('article').filter({hasText:'Разработчик Б1'})
    await matches.nth(1).waitFor()
    assert.equal(await matches.count(),2)
    assert.equal((await query('Б1')).total,2)
    console.log('А14 OK')
  } finally {await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
