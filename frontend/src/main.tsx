import React, { useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, BarChart3, Blocks, BookOpen, Boxes, Braces, ChevronDown, CircleHelp, ClipboardList, Database, FileBarChart, FlaskConical, GitBranch, LayoutDashboard, ListChecks, Menu, PanelTop, Settings, Sparkles, WandSparkles, X } from 'lucide-react'
import { api, type Artifact, type Config, type Project } from './api'
import { Context, type Page, Button, Busy } from './ui'
import { Dashboard } from './dashboard'
import { ModuleView } from './views'
import './style.css'

const groups: {label:string; items: [Page, React.ComponentType<{size?:number}>][]}[] = [
  {label:'WORKSPACE',items:[['Overview',LayoutDashboard],['Projects',Boxes],['API Workspace',PanelTop],['Schema Inspector',Braces]]},
  {label:'GENERATION',items:[['Data Studio',Database],['Edge Lab',FlaskConical],['Test Scenarios',ClipboardList]]},
  {label:'VALIDATION',items:[['Execution Center',Activity],['Coverage Analysis',BarChart3],['AI Insights',Sparkles],['Reports',FileBarChart]]},
  {label:'SYSTEM',items:[['Settings',Settings]]}
]
function Brand() {
  return <div className="brand"><div className="brand-mark"><svg viewBox="0 0 36 36"><path d="M7 11 18 5l11 6-11 6z M7 17l11 6 11-6 M7 23l11 6 11-6" fill="none" stroke="white" strokeWidth="2.3" strokeLinejoin="round"/></svg></div>
    <div><b>EdgeGen <em>AI</em></b><small>Testing platform</small></div></div>
}
function App() {
  const [page,setPage] = useState<Page>('Overview')
  const [projects,setProjects] = useState<Project[]>([])
  const [artifacts,setArtifacts] = useState<Artifact[]>([])
  const [config,setConfig] = useState<Config>()
  const selected = useRef<number>(Number(localStorage.getItem('edgegen-project')) || 0)
  const [selectedId,setSelectedId] = useState(selected.current)
  const [modal,setModal] = useState(false)
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [mobile,setMobile] = useState(false)
  const [theme,setTheme] = useState(localStorage.getItem('edgegen-theme') || 'dark')
  useEffect(()=>{document.documentElement.dataset.theme=theme;localStorage.setItem('edgegen-theme',theme)},[theme])
  const refresh = useCallback(async()=>{
    const list = await api<Project[]>('/projects')
    setProjects(list)
    if (selected.current && !list.some(p=>p.id===selected.current)) {
      selected.current=0; setSelectedId(0); localStorage.removeItem('edgegen-project')
    }
    if (selected.current) {
      const id=selected.current
      const rows=await api<Artifact[]>('/projects/'+id+'/artifacts')
      if (selected.current===id) setArtifacts(rows)
    } else setArtifacts([])
  },[])
  useEffect(()=>{api<Config>('/config').then(setConfig).catch(e=>setError(e.message));refresh().catch(e=>setError(e.message))},[refresh])
  useEffect(()=>{
    if (!artifacts.some(a=>a.kind==='run' && a.data.status==='running')) return
    const timer=setInterval(()=>refresh().catch(e=>setError(e.message)),1000)
    return ()=>clearInterval(timer)
  },[artifacts,refresh])
  const select=(id:number)=>{
    selected.current=id;setSelectedId(id);localStorage.setItem('edgegen-project',String(id));setArtifacts([])
    refresh().catch(e=>setError(e.message))
  }
  const action=async(fn:()=>Promise<void>)=>{
    setBusy(true);setError('')
    try { await fn();await refresh() } catch(e) {setError(e instanceof Error ? e.message : String(e))}
    finally {setBusy(false)}
  }
  const navigate=(p:Page)=>{setPage(p);setMobile(false);setError('');window.scrollTo(0,0)}
  const project=projects.find(p=>p.id===selectedId)
  const create=async(name:string,domain:string,description:string)=>{
    await action(async()=>{
      const p=await api<Project>('/projects','POST',{name,domain,description})
      const [schema]=await api('/schema/preview','POST',{kind:'template',content:domain})
      await api('/projects/'+p.id+'/schema','POST',schema)
      select(p.id);setModal(false);navigate('API Workspace')
    })
  }
  return <Context.Provider value={{projects,project,artifacts,config,select,navigate,refresh,action,busy,openCreate:()=>setModal(true)}}>
    <div className="shell">
      {mobile && <div className="scrim" onClick={()=>setMobile(false)}/>}
      <aside className={'sidebar '+(mobile?'shown':'')}><Brand/><div className="nav-scroll">
        {groups.map(g=><div className="nav-group" key={g.label}><div className="nav-label">{g.label}</div>
          {g.items.map(([p,Icon])=><button key={p} className={'nav-item '+(page===p?'selected':'')} onClick={()=>navigate(p)}><Icon size={18}/><span>{p}</span>{page===p && <i/>}</button>)}
        </div>)}</div>
        <div className="sidebar-foot"><div className="avatar"><Blocks size={19}/></div><div><b>Local workspace</b><small>Academic edition</small></div></div>
      </aside>
      <div className="main-shell"><header className="topbar"><button className="menu-btn" onClick={()=>setMobile(!mobile)}><Menu size={20}/></button>
        <div className="crumb"><Blocks size={16}/><span>Workspace</span><span className="slash">/</span><b>{page}</b></div>
        <div className="top-actions"><label className="project-select"><GitBranch size={15}/><select value={selectedId} onChange={e=>select(Number(e.target.value))}><option value={0} disabled>Select project</option>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select><ChevronDown size={14}/></label>
          <span className="local-pill"><i/> Local mode</span></div></header>
        <main className="content">
          {error && <div className="error-banner"><span>{error}</span><button onClick={()=>setError('')}><X size={16}/></button></div>}
          {page==='Overview' ? <Dashboard/> : <ModuleView page={page} theme={theme} setTheme={setTheme}/>}
        </main>
      </div>
    </div>
    {modal && <CreateModal close={()=>setModal(false)} create={create}/>}
  </Context.Provider>
}
function CreateModal({close,create}:{close:()=>void;create:(n:string,d:string,s:string)=>Promise<void>}) {
  const [name,setName]=useState('')
  const [domain,setDomain]=useState('users')
  const [description,setDescription]=useState('')
  const [sending,setSending]=useState(false)
  return <div className="modal-overlay" onMouseDown={close}><form className="modal" onMouseDown={e=>e.stopPropagation()} onSubmit={async e=>{e.preventDefault();setSending(true);await create(name,domain,description);setSending(false)}}>
    <div className="panel-head"><div><h2>Create project</h2><p>Start a workspace with a ready-to-review schema.</p></div><button type="button" className="icon-btn" onClick={close}><X size={18}/></button></div>
    <label>Project name<input required maxLength={160} value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Catalog validation"/></label>
    <label>Domain<select value={domain} onChange={e=>setDomain(e.target.value)}><option value="users">User Management</option><option value="products">E-commerce · Products</option><option value="orders">E-commerce · Orders</option><option value="students">Student Management</option><option value="finance">Financial Transactions</option><option value="healthcare">Healthcare Records</option></select></label>
    <label>Description<textarea value={description} onChange={e=>setDescription(e.target.value)} placeholder="Project objective"/></label>
    <div className="actions"><button type="button" className="btn secondary" onClick={close}>Cancel</button><button className="btn" disabled={sending}>{sending?<Busy/>:'Create project'}</button></div>
  </form></div>
}
createRoot(document.getElementById('root')!).render(<App/>)
