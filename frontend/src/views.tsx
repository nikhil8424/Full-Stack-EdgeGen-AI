import { useEffect, useMemo, useState } from 'react'
import { ArrowRight, Download, Play, RefreshCw, Sparkles, Square, Trash2, Upload } from 'lucide-react'
import { api, download, type Artifact } from './api'
import { Badge, Button, Empty, Json, latest, Notice, Panel, ProjectRequired, type Page, useWorkspace } from './ui'

const descriptions: Record<Exclude<Page,'Overview'>,string> = {
  Projects:'Manage project workspaces and their history.',
  'API Workspace':'Import a contract or select a demonstration schema.',
  'Schema Inspector':'Review constraints and edit the active JSON Schema.',
  'Data Studio':'Generate reproducible, fictional datasets from your schema.',
  'Edge Lab':'Explore boundary conditions and functional input variations.',
  'Test Scenarios':'Review and select executable functional test scenarios.',
  'Execution Center':'Run scenarios against the bundled local demonstration APIs.',
  'Coverage Analysis':'Compare generated coverage with actual execution coverage.',
  'AI Insights':'Review evidence and request Gemini-assisted explanations.',
  Reports:'Export datasets and execution evidence.',
  Settings:'Configure your local workspace experience.'
}
function Heading({page}:{page:Exclude<Page,'Overview'>}) {
  return <div className="page-heading"><div className="eyebrow">EDGEGEN WORKSPACE</div><h1>{page}</h1><p>{descriptions[page]}</p></div>
}
export function ModuleView({page,theme,setTheme}:{page:Exclude<Page,'Overview'>;theme:string;setTheme:(s:string)=>void}) {
  const {project}=useWorkspace()
  const global=['Projects','Reports','Settings'].includes(page)
  return <><Heading page={page}/>{!global && !project ? <ProjectRequired/> :
    page==='Projects' ? <Projects/> : page==='API Workspace' ? <ApiWorkspace/> :
    page==='Schema Inspector' ? <Inspector/> : page==='Data Studio' ? <DataStudio/> :
    page==='Edge Lab' ? <EdgeLab/> : page==='Test Scenarios' ? <Scenarios/> :
    page==='Execution Center' ? <Execution/> : page==='Coverage Analysis' ? <Coverage/> :
    page==='AI Insights' ? <Insights/> : page==='Reports' ? <Reports/> :
    <Panel title="Workspace settings" sub="Preferences are saved in this browser.">
      <label>Color theme<select value={theme} onChange={e=>setTheme(e.target.value)}><option value="dark">Dark</option><option value="light">Light</option></select></label>
      <div className="divider"/><p>Gemini credentials are configured on the backend through the .env file.</p>
    </Panel>}</>
}
function Projects() {
  const {projects,project,select,navigate,openCreate,action}=useWorkspace()
  return <Panel title="Project library" sub={projects.length+' projects'} right={<Button onClick={openCreate}>Create project</Button>}>
    {!projects.length ? <Empty>Create your first project to begin.</Empty> :
      <div className="rows">{projects.map(p=><div className="row project-row" key={p.id}>
        <div><b>{p.name}</b><p>{p.description || 'No description'} · {p.domain}</p></div>
        <div className="actions"><Badge tone={project?.id===p.id?'blue':'neutral'}>{project?.id===p.id?'Selected':'Project'}</Badge>
          <Button secondary onClick={()=>{select(p.id);navigate('API Workspace')}}>Open <ArrowRight size={14}/></Button>
          <button className="icon-btn" title="Delete project" onClick={()=>{if(confirm('Delete '+p.name+' and all its history?')) void action(async()=>{await api('/projects/'+p.id,'DELETE')})}}><Trash2 size={16}/></button>
        </div></div>)}</div>}
  </Panel>
}
function ApiWorkspace() {
  const {project,config,artifacts,action,navigate}=useWorkspace()
  const [kind,setKind]=useState('template')
  const [content,setContent]=useState('users')
  const [previews,setPreviews]=useState<any[]>([])
  const [choice,setChoice]=useState(0)
  const active=latest(artifacts,'schema')
  useEffect(()=>{setPreviews([]);setContent(project?.domain || 'users')},[project?.id])
  const preview=()=>void action(async()=>{const p=await api('/schema/preview','POST',{kind,content});setPreviews(p);setChoice(0)})
  const save=()=>void action(async()=>{await api('/projects/'+project!.id+'/schema','POST',previews[choice]);setPreviews([]);navigate('Schema Inspector')})
  return <>
    <Panel title="Contract source" sub="Preview the interpreted contract before saving.">
      <div className="form-grid"><label>Source<select value={kind} onChange={e=>{setKind(e.target.value);setPreviews([]);setContent(e.target.value==='template' ? project!.domain : '')}}>
        <option value="template">Demo template</option><option value="openapi">OpenAPI JSON / YAML</option><option value="jsonschema">JSON Schema</option><option value="sample">Sample JSON</option><option value="natural">Natural language · Gemini</option>
      </select></label>
      {kind==='template' && <label>Template<select value={content} onChange={e=>setContent(e.target.value)}>{config?.templates.map(t=><option key={t.key} value={t.key}>{t.title}</option>)}</select></label>}</div>
      {kind!=='template' && <><label>Contract content<textarea className="code-input" rows={9} value={content} onChange={e=>setContent(e.target.value)} placeholder={kind==='natural'?'Describe fields and explicit constraints…':'Paste JSON or YAML here'}/></label>
        {kind!=='natural' && <label className="file-label"><Upload size={16}/> Read file<input type="file" accept=".json,.yaml,.yml" onChange={async e=>{const f=e.target.files?.[0];if(f)setContent(await f.text())}}/></label>}</>}
      <div className="actions"><Button onClick={preview} disabled={!content}>Preview contract</Button></div>
      {previews.length>0 && <div className="preview"><label>Operation<select value={choice} onChange={e=>setChoice(Number(e.target.value))}>{previews.map((p,i)=><option key={i} value={i}>{p.title}</option>)}</select></label>
        <Json data={previews[choice]}/><Button onClick={save}>Save schema</Button></div>}
    </Panel>
    <Panel title="Active contract" sub="The latest saved schema is used for generation.">
      {active ? <div className="row"><div><b>{active.data.title}</b><p>Version {active.data.version} · {active.data.source} · {active.data.method} {active.data.path}</p></div><Button secondary onClick={()=>navigate('Schema Inspector')}>Inspect <ArrowRight size={15}/></Button></div> : <Empty>No schema saved.</Empty>}
    </Panel>
    <Panel title="Schema history"><div className="rows">{artifacts.filter(a=>a.kind==='schema').map(a=><div className="row" key={a.id}><span>{a.data.title}</span><code>{a.data.version}</code><span>{new Date(a.created).toLocaleString()}</span></div>)}</div></Panel>
  </>
}
function Inspector() {
  const {project,artifacts,action}=useWorkspace()
  const schema=latest(artifacts,'schema')
  const [text,setText]=useState('')
  useEffect(()=>{setText(JSON.stringify(schema?.data.schema || {},null,2))},[schema?.id])
  if(!schema)return <Panel><Empty>Import a contract in API Workspace first.</Empty></Panel>
  const fields=Object.entries(schema.data.schema.properties || {}) as [string,any][]
  return <><Panel title="Field constraints" sub={schema.data.source+' · '+schema.data.version}>
    <div className="table-wrap"><table><thead><tr><th>Field</th><th>Type</th><th>Required</th><th>Constraints</th></tr></thead><tbody>
      {fields.map(([k,v])=><tr key={k}><td><code>{k}</code></td><td>{String(v.type)}</td><td>{schema.data.schema.required?.includes(k)?'Yes':'No'}</td><td>{Object.entries(v).filter(([key])=>key!=='type').map(([key,val])=>key+' '+JSON.stringify(val)).join(' · ') || '—'}</td></tr>)}
    </tbody></table></div></Panel>
    <Panel title="Schema editor" sub="Changes create a new version. Edited contracts require a matching demo template for execution.">
      <textarea className="code-input" rows={15} value={text} onChange={e=>setText(e.target.value)}/>
      <div className="actions"><Button onClick={()=>void action(async()=>{await api('/projects/'+project!.id+'/schema','POST',{...schema.data,schema:JSON.parse(text),source:'user-configured'})})}>Save new version</Button></div>
    </Panel></>
}
function DataStudio() {
  const {project,artifacts,action}=useWorkspace()
  const [count,setCount]=useState(100)
  const [seed,setSeed]=useState(42)
  const [mode,setMode]=useState('realistic')
  const [dataId,setDataId]=useState(0)
  const datasets=artifacts.filter(a=>a.kind==='dataset')
  const data=datasets.find(a=>a.id===dataId) || datasets[0]
  return <><Panel title="Generation controls" sub="The active schema and seed determine the dataset.">
    <div className="form-grid"><label>Dataset size<select value={count} onChange={e=>setCount(+e.target.value)}>{[10,50,100,500,1000].map(n=><option key={n}>{n}</option>)}</select></label>
      <label>Random seed<input type="number" value={seed} onChange={e=>setSeed(+e.target.value)}/></label>
      <label>Generation mode<select value={mode} onChange={e=>setMode(e.target.value)}><option value="realistic">Realistic · Faker</option><option value="random">Random values</option></select></label></div>
    <div className="actions"><Button onClick={()=>void action(async()=>{await api('/projects/'+project!.id+'/datasets','POST',{count,seed,mode});setDataId(0)})}><Play size={15}/> Generate dataset</Button></div>
  </Panel><Panel title="Dataset preview" sub={data ? data.data.count+' records · seed '+data.data.seed+' · '+data.data.milliseconds+' ms' : 'Generated records appear here.'}
    right={data && <div className="actions"><Button secondary onClick={()=>download(data.id,'json')}><Download size={15}/> JSON</Button><Button secondary onClick={()=>download(data.id,'csv')}>CSV</Button></div>}>
    {data && <label>Dataset history<select value={data.id} onChange={e=>setDataId(+e.target.value)}>{datasets.map(d=><option key={d.id} value={d.id}>#{d.id} · seed {d.data.seed} · {d.data.count} records</option>)}</select></label>}
    {data ? <RecordTable records={data.data.records.slice(0,20)}/> : <Empty>No datasets generated.</Empty>}</Panel></>
}
function RecordTable({records}:{records:any[]}) {
  const keys=Object.keys(records[0] || {})
  return <div className="table-wrap"><table><thead><tr>{keys.map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{records.map((r,i)=><tr key={i}>{keys.map(k=><td key={k}>{typeof r[k]==='object'?JSON.stringify(r[k]):String(r[k] ?? 'null')}</td>)}</tr>)}</tbody></table></div>
}
function EdgeLab() {
  const {project,artifacts,action,navigate,config}=useWorkspace()
  const [mode,setMode]=useState('rules')
  const [seed,setSeed]=useState(42)
  const [index,setIndex]=useState(0)
  const suite=latest(artifacts,'suite')
  const cases=suite?.data.cases || []
  const selected=cases[index]
  return <><Panel title="Scenario generator" sub="Generate functional variations using deterministic rules or Gemini assistance.">
    <div className="form-grid"><label>Generation mode<select value={mode} onChange={e=>setMode(e.target.value)}>
      <option value="rules">Boundary and validation rules</option><option value="mutation">Functional mutations</option><option value="pairwise">Pairwise enum combinations</option><option value="adaptive">Adaptive prioritization</option><option value="hybrid" disabled={!config?.gemini_configured}>Hybrid · Gemini</option>
    </select></label><label>Seed<input type="number" value={seed} onChange={e=>setSeed(+e.target.value)}/></label></div>
    <div className="actions"><Button onClick={()=>void action(async()=>{await api('/projects/'+project!.id+'/suites','POST',{seed,mode});setIndex(0)})}><RefreshCw size={15}/> Generate scenarios</Button>
      <Button secondary disabled={!suite} onClick={()=>navigate('Test Scenarios')}>Open test scenarios <ArrowRight size={15}/></Button></div>
    {suite?.data.mode==='pairwise' && <Notice>{suite.data.stats.full} full combinations · {suite.data.stats.reduced} pairwise cases</Notice>}
  </Panel>
  <Panel title="Generated edge cases" sub={suite ? cases.length+' scenarios · '+suite.data.mode : 'Generate scenarios to inspect their payloads.'}>
    {cases.length ? <><div className="form-grid"><label>Inspect scenario<select value={Math.min(index,cases.length-1)} onChange={e=>setIndex(+e.target.value)}>{cases.map((c:any,i:number)=><option key={i} value={i}>{c.id} · {c.name}</option>)}</select></label></div>
      <div className="tags"><Badge tone="blue">{selected?.category}</Badge><Badge tone={selected?.severity==='high'?'amber':'neutral'}>{selected?.severity}</Badge><Badge>{selected?.target}</Badge></div>
      <p>{selected?.reason} · Expected {selected?.expected}</p><Json data={selected?.payload}/></> : <Empty>No scenarios generated.</Empty>}
  </Panel></>
}
function Scenarios() {
  const {artifacts,navigate}=useWorkspace()
  const [suiteId,setSuiteId]=useState(0)
  const suites=artifacts.filter(a=>a.kind==='suite')
  const suite=suites.find(s=>s.id===suiteId) || suites[0]
  const [filter,setFilter]=useState('all')
  const cases=(suite?.data.cases || []).filter((c:any)=>filter==='all' || c.category===filter)
  const categories=[...new Set<string>((suite?.data.cases || []).map((c:any)=>c.category))]
  return <Panel title="Scenario catalog" sub={suite ? suite.data.cases.length+' cases in latest suite' : 'No suite generated.'}
    right={<Button secondary onClick={()=>navigate('Edge Lab')}>Edge Lab <ArrowRight size={15}/></Button>}>
    <div className="form-grid">{suite && <label>Suite history<select value={suite.id} onChange={e=>{setSuiteId(+e.target.value);setFilter('all')}}>{suites.map(s=><option key={s.id} value={s.id}>#{s.id} · {s.data.mode}</option>)}</select></label>}
    <label>Category filter<select value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All categories</option>{categories.map(c=><option key={c}>{c}</option>)}</select></label></div>
    {cases.length ? <div className="table-wrap"><table><thead><tr><th>ID</th><th>Scenario</th><th>Category</th><th>Expected</th><th>Priority</th></tr></thead><tbody>
      {cases.map((c:any)=><tr key={c.id}><td><code>{c.id}</code></td><td>{c.name}</td><td><Badge>{c.category}</Badge></td><td>{c.expected}</td><td>{c.priority}</td></tr>)}
    </tbody></table></div> : <Empty>Generate a suite in Edge Lab.</Empty>}
  </Panel>
}
function Execution() {
  const {project,artifacts,action,navigate}=useWorkspace()
  const suites=artifacts.filter(a=>a.kind==='suite')
  const [suiteId,setSuiteId]=useState(0)
  const suite=suites.find(s=>s.id===suiteId) || suites[0]
  const runs=artifacts.filter(a=>a.kind==='run')
  const [selected,setSelected]=useState<string[] | null>(null)
  const [flawed,setFlawed]=useState(true)
  const [runId,setRunId]=useState<number>(0)
  const [resultIndex,setResultIndex]=useState(0)
  useEffect(()=>{setSelected(null)},[suite?.id])
  const run=runs.find(r=>r.id===runId) || runs[0]
  const results=run?.data.results || []
  const result=results[resultIndex] || results[0]
  const start=(suiteId:number,ids:string[] | null)=>void action(async()=>{
    const r=await api('/projects/'+project!.id+'/runs','POST',{suite_id:suiteId,ids,flawed})
    setRunId(r.id);setResultIndex(0)
  })
  return <><Panel title="Execution controls" sub="Requests run only against the bundled local API via HTTPX.">
    {!suite ? <Empty>Generate a suite in Edge Lab first.</Empty> : <>
      <div className="form-grid"><label>Suite<select value={suite.id} onChange={e=>setSuiteId(+e.target.value)}>{suites.map(s=><option key={s.id} value={s.id}>#{s.id} · {s.data.mode} · {s.data.cases.length} cases</option>)}</select></label>
      <label>Demo configuration<select value={flawed?'flawed':'normal'} onChange={e=>setFlawed(e.target.value==='flawed')}><option value="flawed">Seeded functional defects</option><option value="normal">Correct validation</option></select></label></div>
      <div className="actions"><Button onClick={()=>start(suite.id,selected)} disabled={selected!==null && !selected.length}><Play size={15}/> Run {selected===null?'suite':'selected'}</Button>
      <Button secondary onClick={()=>setSelected(null)}>Select all</Button>
      <Button secondary onClick={()=>setSelected([])}>Clear selection</Button></div>
      <div className="case-picker">{suite.data.cases.map((c:any)=><label className="check" key={c.id}><input type="checkbox" checked={selected===null || selected.includes(c.id)} onChange={e=>{
        const ids=selected || suite.data.cases.map((x:any)=>x.id)
        setSelected(e.target.checked?[...ids,c.id]:ids.filter((id:string)=>id!==c.id))
      }}/><code>{c.id}</code> {c.name}</label>)}</div>
    </>}
  </Panel><Panel title="Run history" sub="Execution results are stored in the workspace.">
    {runs.length ? <label>Inspect run<select value={run?.id || 0} onChange={e=>{setRunId(+e.target.value);setResultIndex(0)}}>{runs.map(r=><option key={r.id} value={r.id}>Run #{r.id} · {r.data.status} · {new Date(r.created).toLocaleString()}</option>)}</select></label> : <Empty>No runs yet.</Empty>}
    {run && <><div className="row"><Badge tone={run.data.status==='running'?'blue':'neutral'}>{run.data.status}</Badge>
      <span>{run.data.completed} / {run.data.total} requests</span>
      {run.data.status==='running' && <Button danger onClick={()=>void action(async()=>{await api('/runs/'+run.id+'/stop','POST')})}><Square size={14}/> Stop</Button>}</div>
      <div className="progress"><i style={{width:(100*run.data.completed/run.data.total)+'%'}}/></div>
      <div className="table-wrap"><table><thead><tr><th>Case</th><th>Outcome</th><th>HTTP</th><th>Time</th></tr></thead><tbody>{results.map((r:any,i:number)=><tr className="clickable" key={i} onClick={()=>setResultIndex(i)}>
        <td>{r.case.id} · {r.case.name}</td><td><Badge tone={r.passed?'green':'red'}>{r.passed?'Passed':'Failed'}</Badge></td><td>{r.status}</td><td>{r.milliseconds} ms</td>
      </tr>)}</tbody></table></div></>}
  </Panel>
  {result && run && <Panel title="Request and response evidence" sub={result.reason || 'Behavior matches the contract.'}
    right={<Button secondary onClick={()=>void action(async()=>{await api('/projects/'+project!.id+'/runs','POST',{suite_id:run.data.suite_id,ids:[result.case.id],flawed:run.data.flawed});setRunId(0);setResultIndex(0)})}>Reproduce case</Button>}>
    <div className="split"><div><h3>{result.method} {result.path}</h3><p>Expected: {result.case.expected}</p><Json data={result.case.payload}/></div>
      <div><h3>HTTP {result.status}</h3><p>{result.milliseconds} ms</p><Json data={result.response}/></div></div>
  </Panel>}
  <button className="text-btn" onClick={()=>navigate('Edge Lab')}>Generate another suite <ArrowRight size={15}/></button></>
}
function Coverage() {
  const {project,artifacts,action,config}=useWorkspace()
  const [data,setData]=useState<any>()
  const [error,setError]=useState('')
  const [includeAI,setIncludeAI]=useState(false)
  const experiment=latest(artifacts,'experiment')
  useEffect(()=>{if(project)api('/projects/'+project.id+'/coverage').then(setData).catch(e=>setError(e.message))},[project?.id,artifacts])
  if(error)return <Notice>{error}</Notice>
  if(!data)return <Panel><Empty>Loading coverage…</Empty></Panel>
  return <><Panel title="Coverage measurement" sub="Generated scenarios and executed requests are measured separately.">
    <div className="split">{['generated','executed'].map(mode=><div className="coverage-box" key={mode}><h3>{mode==='generated'?'Generated':'Executed'}</h3>
      {['constraint','boundary'].map(metric=><div key={metric} className="coverage-line"><div className="row"><span>{metric}</span><b>{data[mode][metric]}%</b></div><div className="progress"><i style={{width:data[mode][metric]+'%'}}/></div></div>)}
      <p>Categories: {data[mode].categories.join(', ') || 'None'}</p></div>)}</div>
  </Panel><Panel title="Untested constraints" sub="Based on executed cases.">
    {data.executed.missing.length ? <div className="tags">{data.executed.missing.map((s:string)=><Badge key={s} tone="amber">{s}</Badge>)}</div> : <Empty>No missing constraints in the current inventory.</Empty>}
  </Panel><Panel title="Recommended next tests" sub="Unexecuted scenarios prioritized by constraint and boundary gaps.">
    {data.recommendations.length ? data.recommendations.map((c:any)=><div className="row" key={c.id}><code>{c.id}</code><span>{c.name}</span><Badge>{c.category}</Badge></div>) : <Empty>No pending generated cases.</Empty>}
  </Panel><Panel title="Academic comparison experiment" sub="Compare random, rule-based and optionally Gemini-assisted generation using the same local contract and request budget.">
    <label className="check"><input type="checkbox" checked={includeAI} disabled={!config?.gemini_configured} onChange={e=>setIncludeAI(e.target.checked)}/> Include Gemini suggestions</label>
    <div className="actions"><Button onClick={()=>void action(async()=>{await api('/projects/'+project!.id+'/experiments','POST',{seed:42,budget:30,include_ai:includeAI})})}>Run comparison</Button></div>
    {experiment && <><div className="table-wrap"><table><thead><tr><th>Method</th><th>Cases</th><th>Constraints</th><th>Boundaries</th><th>Mismatches</th><th>Generation</th><th>Execution</th><th>Duplicates</th></tr></thead><tbody>
      {Object.entries(experiment.data.results).map(([method,r]:[string,any])=><tr key={method}><td>{method}</td>{r.status==='measured' ?
        <><td>{r.cases}</td><td>{r.constraint_coverage}%</td><td>{r.boundary_coverage}%</td><td>{r.mismatches}</td><td>{r.generation_ms} ms</td><td>{r.execution_ms} ms</td><td>{r.duplicate_rate}%</td></> :
        <td colSpan={7}>{r.reason}</td>}</tr>)}</tbody></table></div><p>{experiment.data.methodology}</p><p>{experiment.data.limitations}</p></>}
  </Panel></>
}
function Insights() {
  const {artifacts,config,action}=useWorkspace()
  const defects=artifacts.filter(a=>a.kind==='defect')
  return <><Panel title="Explanation provider" sub="Gemini explanations use stored request and response evidence.">
    <Badge tone={config?.gemini_configured?'green':'amber'}>{config?.gemini_configured?'Gemini configured':'Gemini not configured'}</Badge>
    {!config?.gemini_configured && <p>Set GEMINI_API_KEY in the backend .env file and restart to enable AI explanations.</p>}
  </Panel><Panel title="Potential functional defects" sub="Observed mismatches are candidates for review.">
    {!defects.length ? <Empty>Run a suite against the seeded-defect demo to collect evidence.</Empty> : defects.map(d=><div className="defect" key={d.id}>
      <div className="row"><b>{d.data.category}</b><Badge tone="amber">Hypothesis</Badge></div><p>{d.data.explanation}</p>
      <details><summary>Execution evidence</summary><Json data={d.data.evidence}/></details>
      {d.data.ai_hypothesis && <><h3>AI hypothesis</h3><Json data={d.data.ai_hypothesis}/></>}
      <div className="actions"><Button secondary disabled={!config?.gemini_configured} onClick={()=>void action(async()=>{await api('/defects/'+d.id+'/explain','POST')})}><Sparkles size={15}/> Explain with Gemini</Button></div>
    </div>)}
  </Panel></>
}
function Reports() {
  const {artifacts,project}=useWorkspace()
  const rows=artifacts.filter(a=>['dataset','run','suite'].includes(a.kind))
  return <Panel title="Export library" sub={project?'Exports for '+project.name:'Select a project to view its exports.'}>
    {!rows.length ? <Empty>No exportable records yet.</Empty> : rows.map(a=><div className="row" key={a.id}>
      <div><b>{a.kind} #{a.id}</b><p>{new Date(a.created).toLocaleString()}</p></div>
      <div className="actions"><Button secondary onClick={()=>download(a.id,'json')}><Download size={14}/> JSON</Button>
        {a.kind==='dataset' && <Button secondary onClick={()=>download(a.id,'csv')}>CSV</Button>}
        {a.kind==='run' && <Button secondary onClick={()=>download(a.id,'pdf')}>PDF</Button>}</div>
    </div>)}
  </Panel>
}
