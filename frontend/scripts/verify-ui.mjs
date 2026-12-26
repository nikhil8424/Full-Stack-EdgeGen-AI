import { chromium } from 'playwright-core'
import { mkdir } from 'node:fs/promises'

const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const browser = await chromium.launch({ executablePath, headless: true, args: ['--no-proxy-server'] })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
const errors = []
page.on('pageerror', error => errors.push(error.message))
let projectId
try {
  await page.goto('http://127.0.0.1:5173/')
  const existing = await (await page.request.get('http://127.0.0.1:5173/api/projects')).json()
  const name = process.env.KEEP_DEMO === '1' && !existing.some(p=>p.name==='Product validation demo')
    ? 'Product validation demo' : 'UI verification '+Date.now()
  await page.getByRole('button', { name: 'Create project', exact: true }).click()
  await page.getByLabel('Project name').fill(name)
  await page.getByLabel('Domain').selectOption('products')
  await page.getByRole('button', { name: 'Create project', exact: true }).last().click()
  await page.getByRole('heading', { name: 'API Workspace' }).waitFor()
  const projects = await (await page.request.get('http://127.0.0.1:5173/api/projects')).json()
  projectId = projects.find(p => p.name === name).id
  await page.getByRole('button', { name: 'Data Studio', exact: true }).click()
  await page.getByRole('button', { name: 'Generate dataset' }).click()
  await page.getByText('100 records · seed', { exact: false }).waitFor()
  await page.getByRole('button', { name: 'Edge Lab', exact: true }).click()
  await page.getByRole('button', { name: 'Generate scenarios' }).click()
  await page.getByText(/scenarios · rules/).waitFor()
  await page.getByRole('button', { name: 'Execution Center', exact: true }).click()
  await page.getByRole('button', { name: 'Run suite' }).click()
  await page.getByText('completed', { exact: true }).waitFor({ timeout: 30000 })
  await page.getByRole('button', { name: 'Coverage Analysis', exact: true }).click()
  await page.getByText('Coverage measurement').waitFor()
  await page.getByRole('button', { name: 'Run comparison' }).click()
  await page.getByText('Same schema, seed', { exact: false }).waitFor()
  await page.getByRole('button', { name: 'Overview', exact: true }).click()
  await page.getByText('Live metrics').waitFor()
  await page.waitForTimeout(800)
  if (process.env.KEEP_DEMO === '1') {
    await mkdir('../docs', { recursive: true })
    await page.screenshot({ path: '../docs/dashboard.png', fullPage: true })
  }
  if (errors.length) throw new Error(errors.join('\n'))
  console.log('UI workflow passed. Project:', projectId)
} finally {
  if (projectId && process.env.KEEP_DEMO !== '1') {
    await page.request.delete('http://127.0.0.1:5173/api/projects/' + projectId)
  }
  await browser.close()
}
