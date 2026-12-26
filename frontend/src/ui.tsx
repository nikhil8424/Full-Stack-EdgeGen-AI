import { createContext, useContext, type ReactNode } from 'react'
import { AlertCircle, LoaderCircle, Inbox } from 'lucide-react'
import type { Artifact, Config, Project } from './api'

export type Page = 'Overview' | 'Projects' | 'API Workspace' | 'Schema Inspector' | 'Data Studio' | 'Edge Lab' | 'Test Scenarios' | 'Execution Center' | 'Coverage Analysis' | 'AI Insights' | 'Reports' | 'Settings'
export type Workspace = {
  projects: Project[]; project?: Project; artifacts: Artifact[]; config?: Config
  select: (id: number) => void; navigate: (p: Page) => void; refresh: () => Promise<void>
  action: (fn: () => Promise<void>) => Promise<void>; busy: boolean; openCreate: () => void
}
export const Context = createContext<Workspace>(null!)
export const useWorkspace = () => useContext(Context)
export const latest = (items: Artifact[], kind: string) => items.find(a => a.kind === kind)
export function Panel({ title, sub, children, right }: { title?: string; sub?: string; children: ReactNode; right?: ReactNode }) {
  return <section className="panel">{title && <div className="panel-head"><div><h2>{title}</h2>{sub && <p>{sub}</p>}</div>{right}</div>}{children}</section>
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty"><Inbox size={25}/><span>{children}</span></div>
}
export function Button({ children, onClick, secondary, disabled, danger }: {
  children: ReactNode; onClick?: () => void; secondary?: boolean; disabled?: boolean; danger?: boolean
}) {
  const { busy } = useWorkspace()
  return <button className={danger ? 'btn danger' : secondary ? 'btn secondary' : 'btn'} disabled={disabled || busy} onClick={onClick}>{children}</button>
}
export function ProjectRequired() {
  const { openCreate } = useWorkspace()
  return <Panel><Empty>Create a project to start working with this module.</Empty><div className="center"><Button onClick={openCreate}>Create project</Button></div></Panel>
}
export function Json({ data }: { data: unknown }) {
  return <pre className="json">{JSON.stringify(data, null, 2)}</pre>
}
export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: string }) {
  return <span className={'badge '+tone}>{children}</span>
}
export function Notice({ children }: { children: ReactNode }) {
  return <div className="notice"><AlertCircle size={17}/>{children}</div>
}
export function Busy() { return <LoaderCircle className="spin" size={16}/> }
