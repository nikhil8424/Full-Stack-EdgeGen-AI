export type Project = { id: number; name: string; description: string; domain: string; created: string }
export type Artifact = { id: number; kind: string; data: any; created: string }
export type Config = { gemini_configured: boolean; templates: {key: string; title: string; executable: boolean}[] }
export async function api<T = any>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch('/api' + path, { method, headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body) })
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data))
  return data
}
export function download(id: number, format: string) {
  const a = document.createElement('a')
  a.href = '/api/artifacts/' + id + '/export/' + format
  a.download = ''
  a.click()
}
