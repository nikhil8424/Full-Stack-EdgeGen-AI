import { chromium } from 'playwright-core'
import { mkdir } from 'node:fs/promises'
const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless:true,args:['--no-proxy-server']})
try {
  const page=await browser.newPage({viewport:{width:1440,height:1000}})
  await page.goto('http://127.0.0.1:5173/')
  await page.getByText('Live metrics').waitFor()
  await page.getByText('Requests', {exact:true}).first().waitFor()
  await page.waitForTimeout(1500)
  await mkdir('../docs',{recursive:true})
  await page.screenshot({path:'../docs/dashboard.png',fullPage:true})
} finally { await browser.close() }
