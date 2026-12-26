import { Activity, ArrowRight, Boxes, CheckCircle2, Database, FlaskConical, Gauge, Layers3, ShieldAlert, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from './api'
import { Badge, Button, Empty, Panel, useWorkspace } from './ui'

function HeroArt() {
  return <svg className="hero-art" viewBox="0 0 360 190" aria-hidden="true">
    <defs><linearGradient id="face" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#8086ff" stopOpacity=".55"/><stop offset="1" stopColor="#404bb9" stopOpacity=".04"/></linearGradient></defs>
    <g stroke="#818aff" strokeWidth="1" fill="none">
      {[0,1,2,3,4,5,6].map(i => <g key={i} opacity=".22"><path d={`M ${20+i*30} 115 l 105 55`}/><path d={`M ${80+i*30} 170 l 105 -55`}/></g>)}
      {[0,1,2].map(i => <g key={i} transform={`translate(0 ${-i*28})`} opacity={.65+i*.15}>
        <path d="M83 109 L176 62 L269 109 L176 156 Z" fill="url(#face)"/>
        <path d="M83 109 L83 117 L176 165 L269 117 L269 109 M176 156 V165"/>
      </g>)}
      <path d="M176 7 V23 M168 15 H184" stroke="#b7bdff" strokeWidth="2"/>
      <circle cx="83" cy="109" r="3" fill="#9fa7ff"/><circle cx="269" cy="53" r="3" fill="#9fa7ff"/>
    </g>
  </svg>
}
export function Dashboard() {
  const { navigate, openCreate, artifacts } = useWorkspace()
  const [stats,setStats] = useState<any>()
  useEffect(() => { api('/overview').then(setStats).catch(() => setStats(undefined)) }, [artifacts])
  const cards = [
    ['Projects',stats?.projects,Boxes,'violet'], ['Synthetic records',stats?.records,Database,'blue'],
    ['Generated cases',stats?.cases,Layers3,'purple'], ['Tests executed',stats?.executed,FlaskConical,'cyan'],
    ['Passed',stats?.passed,CheckCircle2,'green'], ['Failed',stats?.failed,XCircle,'red'],
    ['Potential defects',stats?.defects,ShieldAlert,'amber'], ['Constraint coverage',stats?.constraint_coverage !== undefined ? stats.constraint_coverage+'%' : '—',Gauge,'blue']
  ] as const
  const distribution = [{name:'Passed',value:stats?.passed || 0},{name:'Failed',value:stats?.failed || 0}]
  const categories = Object.entries(stats?.categories || {}).map(([name,value]) => ({name,value}))
  return <>
    <div className="hero"><div className="hero-copy"><div className="eyebrow"><span className="live-dot"/> INTELLIGENT FUNCTIONAL TESTING</div>
      <h1>EdgeGen AI</h1><p>Generate. Stress-Test. Discover.</p>
      <div className="hero-actions"><Button onClick={openCreate}>Create project <ArrowRight size={16}/></Button>
        <button className="text-btn" onClick={() => navigate('Projects')}>View projects <ArrowRight size={15}/></button></div></div><HeroArt/></div>
    <div className="section-title"><div><h2>Workspace overview</h2><p>Activity across your projects</p></div><Badge tone="blue"><Activity size={13}/> Live metrics</Badge></div>
    <div className="metrics">{cards.map(([label,value,Icon,color]) => <div className="metric" key={label}>
      <div className={'metric-icon '+color}><Icon size={19}/></div><span>{label}</span><strong>{value ?? '—'}</strong>
    </div>)}</div>
    <div className="chart-grid">
      <Panel title="Execution outcomes" sub="Results from all completed requests">
        {stats?.executed ? <div className="donut"><div className="donut-visual"><ResponsiveContainer width="100%" height={180}><PieChart><Pie data={distribution} dataKey="value" innerRadius={55} outerRadius={75} paddingAngle={3} isAnimationActive={false} stroke="none">{distribution.map((_,i)=><Cell key={i} fill={i ? '#f16c83' : '#42c9a0'}/>)}</Pie><Tooltip/></PieChart></ResponsiveContainer><div className="donut-center"><b>{stats.executed}</b><span>Requests</span></div></div>
          <div className="legend"><span><i style={{background:'#42c9a0'}}/>Passed</span><span><i style={{background:'#f16c83'}}/>Failed</span></div></div>
          : <Empty>Run a test suite to see execution outcomes.</Empty>}
      </Panel>
      <Panel title="Edge-case distribution" sub="Executed cases by category">
        {categories.length ? <ResponsiveContainer width="100%" height={205}><BarChart data={categories}><CartesianGrid stroke="#29334a" vertical={false}/><XAxis dataKey="name" tick={{fill:'#9daac0',fontSize:10}}/><YAxis tick={{fill:'#9daac0',fontSize:10}}/><Tooltip/><Bar dataKey="value" fill="#777cf4" radius={[4,4,0,0]} isAnimationActive={false}/></BarChart></ResponsiveContainer>
          : <Empty>Execute generated cases to populate this chart.</Empty>}
      </Panel>
    </div>
    <div className="chart-grid"><Panel title="Execution timeline" sub="Recent runs">
      {stats?.timeline?.length ? <><ResponsiveContainer width="100%" height={145}><LineChart data={stats.timeline.slice(-10)}><CartesianGrid stroke="#29334a" vertical={false}/><XAxis dataKey="id" tick={{fill:'#9daac0',fontSize:10}}/><YAxis tick={{fill:'#9daac0',fontSize:10}}/><Tooltip/><Line dataKey="passed" stroke="#42c9a0" isAnimationActive={false}/><Line dataKey="failed" stroke="#f16c83" isAnimationActive={false}/></LineChart></ResponsiveContainer>
        <div className="rows">{stats.timeline.slice(-5).reverse().map((r:any)=><div className="row" key={r.id}><span>Run #{r.id}</span><span>{r.completed} requests</span><Badge>{r.status}</Badge></div>)}</div></> : <Empty>No execution runs yet.</Empty>}
    </Panel><Panel title="Endpoint activity" sub="Requests by local endpoint">
      {Object.keys(stats?.endpoints || {}).length ? <div className="rows">{Object.entries(stats.endpoints).map(([k,v])=><div className="row" key={k}><code>{k}</code><Badge>{String(v)} requests</Badge></div>)}</div> : <Empty>Endpoint activity will appear after execution.</Empty>}
    </Panel></div>
    <Panel title="Coverage breakdown" sub="Executed coverage across active project contracts.">
      {['constraint','boundary','category'].map(k=><div className="coverage-line" key={k}><div className="row"><span>{k}</span><b>{stats?.[k+'_coverage'] ?? '—'}%</b></div>
        <div className="progress"><i style={{width:(stats?.[k+'_coverage'] || 0)+'%'}}/></div></div>)}
    </Panel>
  </>
}
