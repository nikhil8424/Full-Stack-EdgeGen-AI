import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
const frontend = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const root = path.dirname(frontend)
const env = { ...process.env, PYTHONPATH: [path.join(root, '.deps'), root, process.env.PYTHONPATH].filter(Boolean).join(path.delimiter) }
const children = []
function start(command, args, cwd) {
  const child = spawn(command, args, { cwd, env, stdio: 'inherit', windowsHide: true })
  children.push(child)
  return child
}
async function ready(url) {
  for (let i=0; i<60; i++) {
    try { if ((await fetch(url, {signal: AbortSignal.timeout(1000)})).ok) return } catch {}
    await new Promise(resolve=>setTimeout(resolve, 500))
  }
  throw new Error('Local server did not become ready: '+url)
}
try {
  start(process.env.PYTHON || 'python', ['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','8000'], root)
  start(process.execPath, ['node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','5173','--strictPort'], frontend)
  await ready('http://127.0.0.1:8000/api/config')
  await ready('http://127.0.0.1:5173/')
  const test = start(process.execPath, [process.env.CAPTURE_ONLY === '1' ? 'scripts/capture-dashboard.mjs' : 'scripts/verify-ui.mjs'], frontend)
  const code = await new Promise(resolve=>test.on('exit',resolve))
  if (code) process.exitCode = Number(code)
} finally {
  for (const child of children) if (!child.killed) child.kill()
}
