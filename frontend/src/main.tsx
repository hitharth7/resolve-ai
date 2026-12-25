import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import './style.css'

type Service = { id: string; requires: string[]; healthy: boolean | null }
type Window = { end: number; samples: number; cpu_pct: number | null; rss_mib: number | null; p95_ms: number | null; error_rate: number | null }
type Metrics = { source: string; status: string; signals: string[]; windows: Window[] }
type Report = { status: string; probable_cause: string; affected_services: string[]; remediation: string; uncertainty: string; observations: {text:string; evidence_id:string}[]; support: string[]; document_refs: string[] }
type Incident = { id: string; started: number; provider: string; report: Report }
type Detail = Incident & { elapsed_seconds: number; evidence: { id: string; tool: string; service: string; data: unknown }[]; trace: {timestamp:number; tool:string; status:string; error?:string; evidence_id?:string}[]; hypotheses: {cause:string; status:string; support:string[]; contradiction:string[]; missing:string[]}[] }
type Evaluation = { status?: string; source?: string; provider?: string; runs?: number; summary?: Record<string, {accuracy:number; mean_seconds:number; mean_tool_calls:number; citation_validity:number}>; detection?: Record<string,Record<string,number|null>>; per_run?: {mode:string; case:string; seed:number; expected:string; actual:string; correct:boolean}[] }
const label = (value: string) => value.replaceAll('_', ' ')
const clock = (value: number) => new Date(value * 1000).toLocaleTimeString()
type LiveEvaluation = {source?:string; provider?:string; runs?: {fault:string; expected:string; actual:string; signals:string[]; recovered:boolean; traffic_statuses:Record<string,number>}[]}
const headings = ['Infrastructure', 'Investigations', 'Chaos lab', 'Evaluation']

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || 'Request failed (' + response.status + ')')
  return response.json()
}

function useApi<T>(path: string, refresh = 0) {
  const [state, set] = useState<{value?:T; error?:string}>({})
  useEffect(() => {
    let active = true
    const load = () => request<T>('/api' + path).then(value => active && set({value})).catch(error => active && set({error: error.message}))
    void load()
    const timer = refresh ? window.setInterval(load, refresh) : undefined
    return () => { active = false; window.clearInterval(timer) }
  }, [path, refresh])
  return state
}

function Notice({error, empty}: {error?:string; empty?:string}) {
  return <p role={error ? 'alert' : 'status'} className={error ? 'error' : 'muted'}>{error || empty || 'Loading…'}</p>
}

function Infrastructure() {
  const services = useApi<Service[]>('/services', 5000)
  const metrics = useApi<Metrics>('/metrics', 5000)
  const windows = metrics.value?.windows.map(row => ({...row, time:clock(row.end), error_rate:row.error_rate === null ? null : row.error_rate * 100}))
  return <>
    <section><h2>Service dependencies</h2>
      {services.value ? <div className="flex flex-wrap gap-3">{services.value.map(service => <div className="service" key={service.id}>
        <div className="flex justify-between gap-4"><strong>{service.id}</strong><span className={service.healthy === null ? 'muted' : service.healthy ? 'good' : 'error'}>{service.healthy === null ? 'Unknown' : service.healthy ? 'Healthy' : 'Degraded'}</span></div>
        <small>{service.requires.length ? 'Calls ' + service.requires.join(', ') : 'No downstream services'}</small>
      </div>)}</div> : <Notice error={services.error}/>}
    </section>
    <section><h2>Current alerts</h2>{metrics.value ? <p>{metrics.value.signals.map(label).join(' · ') || (metrics.value.status === 'missing' ? 'Waiting for fresh measurements' : 'No thresholds crossed')}</p> : <Notice error={metrics.error}/>}</section>
    {windows?.some(row => row.samples) ? <div className="grid gap-4 md:grid-cols-2">{([
      ['CPU utilization (%)','cpu_pct'], ['Resident memory (MiB)','rss_mib'], ['Request p95 (ms)','p95_ms'], ['HTTP 5xx (%)','error_rate'],
    ] as const).map(([heading,key]) => <section key={key}><h2>{heading}</h2><ResponsiveContainer width="100%" height={180}><LineChart data={windows}>
      <CartesianGrid stroke="#e2e8f0" vertical={false}/><XAxis dataKey="time" minTickGap={30}/><YAxis width={44}/><Tooltip/>
      <Line type="linear" dataKey={key} stroke="#2959a6" strokeWidth={2} dot={false} isAnimationActive={false}/>
    </LineChart></ResponsiveContainer></section>)}</div> : <section><Notice error={metrics.error} empty={metrics.value ? 'No measured windows yet' : undefined}/></section>}
  </>
}

function Investigations() {
  const incidents = useApi<Incident[]>('/incidents', 3500)
  const [detail, select] = useState<Detail>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function open(id?: string) {
    setBusy(true); setError('')
    try {
      select(await request<Detail>(id ? '/api/incidents/' + id : '/api/incidents/investigate', id ? undefined :
        {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({window_seconds:60})}))
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }
  return <>
    <section>
      <button type="button" disabled={busy} onClick={() => void open()}>Investigate last 60 seconds</button>
      {busy && <Notice empty="Waiting for investigation response…"/>}
      {error && <Notice error={error}/>}
      <h2 className="mt-5">Recent incidents</h2>
      {incidents.value?.length ? <ul>{incidents.value.map(item => <li key={item.id}><button className="link" disabled={busy} onClick={() => void open(item.id)}>{clock(item.started)} · {label(item.report.probable_cause)} · {item.provider}</button></li>)}</ul> :
        <Notice error={incidents.error} empty={incidents.value ? 'No investigations yet' : undefined}/>}
    </section>
    {detail && <>
      <section><h2>Diagnosis</h2><p className="text-lg font-semibold capitalize">{label(detail.report.probable_cause)}</p>
        <p>{detail.report.status} · {detail.provider} provider · {detail.elapsed_seconds}s</p>
        <p>{detail.report.uncertainty}</p>
        <p>Affected services · {detail.report.affected_services.join(', ') || 'Undetermined'}</p>
        <p>{detail.report.remediation}</p><p className="muted">Human review required</p>
        {detail.report.document_refs.length > 0 && <p>Sources · {detail.report.document_refs.join(', ')}</p>}
        <ul>{detail.report.observations.map(obs => <li key={obs.evidence_id + obs.text}>{obs.text} <a href={'#' + obs.evidence_id}>{obs.evidence_id}</a></li>)}</ul>
      </section>
      <section><h2>Competing hypotheses</h2>{detail.hypotheses.map(item => <details key={item.cause}><summary>{label(item.cause)} · {item.status}</summary>
        <p>Support · {item.support.join(', ') || 'None'}</p><p>Contradictions · {item.contradiction.join(', ') || 'None'}</p>
        {item.missing.length > 0 && <p>Missing · {item.missing.join(', ')}</p>}
      </details>)}</section>
      <section><h2>Tool timeline and evidence</h2>{detail.trace.map((row, i) => <p key={i}>{clock(row.timestamp)} · {label(row.tool)} · {row.status} {row.error} {row.evidence_id && <a href={'#' + row.evidence_id}>{row.evidence_id}</a>}</p>)}
        {detail.evidence.map(item => <details id={item.id} key={item.id}><summary>{item.id} · {label(item.tool)} · {item.service}</summary><pre>{JSON.stringify(item.data, null, 2)}</pre></details>)}
      </section>
    </>}
  </>
}

function Chaos() {
  const [token, setToken] = useState('')
  const [mode, setMode] = useState('errors')
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [expires, setExpires] = useState(0)
  useEffect(() => {
    if (!expires) return
    const timer = window.setTimeout(() => setStatus('Lease expired. Check Infrastructure for measured recovery.'), Math.max(0, expires - Date.now()))
    return () => window.clearTimeout(timer)
  }, [expires])
  async function change(next: string) {
    setError(''); setBusy(true)
    try {
      const response = await request<{mode:string; seconds:number}>('/lab/control', {method:'POST',
        headers:{'Content-Type':'application/json', 'X-Lab-Token':token},
        body:JSON.stringify({mode:next, seconds:40})})
      setExpires(next === 'healthy' ? 0 : Date.now() + response.seconds * 1000)
      setStatus(next === 'healthy' ? 'Reset accepted. Check Infrastructure for measured recovery.' : 'Active · ' + response.mode + ' · ' + response.seconds + 's')
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }
  return <section><h2>Local fault controls</h2>
    <div className="flex flex-wrap items-end gap-3">
      <label>Lab token<input type="password" value={token} onChange={e => setToken(e.target.value)} /></label>
      <label>Scenario<select value={mode} onChange={event => setMode(event.target.value)}><option value="errors">HTTP 500 spike</option><option value="cpu">CPU workload</option><option value="latency">Backend latency</option></select></label>
      <button disabled={busy || !token} onClick={() => void change(mode)}>Start 40-second lease</button>
      <button disabled={busy || !token} onClick={() => void change('healthy')}>Stop fault</button>
    </div>
    {status && <Notice empty={status}/>}
    {error && <Notice error={error}/>}
    <p className="muted">The database outage scenario uses the local Compose operator script.</p>
  </section>
}

function Benchmarks() {
  const data = useApi<Evaluation>('/evaluation/results')
  const live = useApi<LiveEvaluation>('/evaluation/live')
  if (!data.value?.summary) return <section><Notice error={data.error} empty={data.value ? 'No benchmark results available' : undefined}/></section>
  const rows = Object.entries(data.value.summary).map(([mode, row]) => ({mode:label(mode), ...row}))
  return <>
    <section><h2>Diagnostic accuracy</h2><p className="muted">{data.value.runs} {data.value.source} scenario runs · {data.value.provider} provider</p>
      <ResponsiveContainer width="100%" height={220}><BarChart data={rows}><CartesianGrid stroke="#e2e8f0" vertical={false}/>
        <XAxis dataKey="mode" interval={0} tick={{fontSize:11}}/><YAxis domain={[0,1]}/><Tooltip/><Bar dataKey="accuracy" fill="#2959a6" isAnimationActive={false}/></BarChart></ResponsiveContainer>
      <table><thead><tr><th>Approach</th><th>Accuracy</th><th>Mean calls</th><th>Mean seconds</th></tr></thead>
        <tbody>{rows.map(row => <tr key={row.mode}><td>{row.mode}</td><td>{(row.accuracy * 100).toFixed(1)}%</td><td>{row.mean_tool_calls.toFixed(1)}</td><td>{row.mean_seconds.toFixed(3)}</td></tr>)}</tbody></table>
    </section>
    <section><h2>Detection metrics</h2><table><thead><tr><th>Detector</th><th>Precision</th><th>Recall</th><th>F1</th><th>False positives</th><th>Mean delay</th></tr></thead>
      <tbody>{Object.entries(data.value.detection || {}).map(([name,row]) => <tr key={name}><td>{label(name)}</td><td>{row.precision?.toFixed(2) ?? '—'}</td><td>{row.recall?.toFixed(2) ?? '—'}</td><td>{row.f1?.toFixed(2) ?? '—'}</td><td>{row.false_positive_rate?.toFixed(2) ?? '—'}</td><td>{row.mean_detected_delay_seconds?.toFixed(1) ?? '—'}s</td></tr>)}</tbody>
    </table></section>
    <section><h2>Live Docker checks</h2>
      {live.value?.runs ? <><p className="muted">{live.value.source} telemetry · {live.value.provider} provider</p>
        <table><thead><tr><th>Fault</th><th>Probable cause</th><th>Measured HTTP statuses</th><th>Recovery</th></tr></thead>
          <tbody>{live.value.runs.map(row => <tr key={row.fault}><td>{label(row.fault)}</td><td>{label(row.actual)}</td>
            <td>{Object.entries(row.traffic_statuses).map(([code,count]) => code + ' × ' + count).join(' · ')}</td><td>{row.recovered ? 'Recovered' : 'Unverified'}</td></tr>)}</tbody>
        </table></> : <Notice error={live.error} empty={live.value ? 'No live checks recorded' : undefined}/>}
    </section>
    <section><h2>Failure analysis</h2><details><summary>Incorrect diagnostic runs</summary><ul>{data.value.per_run?.filter(row => !row.correct).map(row => <li key={row.mode + row.seed}>{row.mode} · {row.case} #{row.seed} · expected {row.expected}, got {row.actual}</li>)}</ul></details></section>
  </>
}

function App() {
  const [tab, choose] = useState(0)
  const panels = [Infrastructure, Investigations, Chaos, Benchmarks]
  const Panel = panels[tab]
  return <><header><div className="frame flex flex-wrap items-center justify-between gap-3"><strong className="text-xl">ResolveAI</strong><nav aria-label="Dashboard">{headings.map((name,i) => <button key={name} aria-current={tab === i ? 'page' : undefined} onClick={() => choose(i)}>{name}</button>)}</nav></div></header>
    <main className="frame"><h1>{headings[tab]}</h1><Panel/></main></>
}

createRoot(document.getElementById('root')!).render(<App/>)
