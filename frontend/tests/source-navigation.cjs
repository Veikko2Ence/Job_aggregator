// Optional live check for А07 and А17. Reads the local catalog without signing in.
// Requires access to a live listing on the first page. Set JOBAGG_SOURCE=trudvsem for Работа России.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined })
  try {
    const page = await browser.newPage({ locale: 'ru-RU' })
    await page.goto('http://localhost:5173/')
    const prefix = process.env.JOBAGG_SOURCE === 'trudvsem'
      ? 'https://trudvsem.ru/vacancy/card/'
      : 'https://arbetsformedlingen.se/platsbanken/annonser/'
    const source = page.locator(`a.source[href^="${prefix}"]`).first()
    const card = page.locator('.job').filter({ has: source }).first()
    const href = await source.getAttribute('href')
    const title = await card.locator('h2').innerText()
    const employer = await card.locator('.job-body small').innerText()
    assert(employer.trim())
    async function checkOriginal(link) {
      assert.equal(await link.getAttribute('href'), href)
      const [popup] = await Promise.all([page.waitForEvent('popup'), link.click()])
      await popup.waitForLoadState('domcontentloaded')
      assert.equal(popup.url(), href)
      await popup.getByText(title).first().waitFor({ timeout: 30000 })
      await popup.getByText(employer).first().waitFor({ timeout: 15000 })
      await popup.close()
    }
    await checkOriginal(source)
    await card.locator('.details-link').click()
    await checkOriginal(page.locator('aside .primary-link'))
    console.log('А07, А17 — переходы на оригинал проверены:', title, employer, href)
  } finally {
    await browser.close()
  }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
