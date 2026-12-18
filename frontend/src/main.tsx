import React, { useEffect, useState, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'
import { money, summary, type Cost, type Finding } from './model'

type Status = { state: 'disconnected' | 'pending' | 'connected'; connection_available: boolean; csrf?: string; account?: string; regions?: string[]; external_id?: string; principal?: string; expires_at?: string }
type Inventory = { kind: string; region: string; count: number | null; complete: boolean }
type Spend = { Amount: string; Unit: string }
type Governance = { budgets: { name: string; type: string; time_unit: string; limit?: Spend; actual?: Spend }[]; budgets_complete: boolean; anomalies: {id: string; start: string; end: string; impact?: number}[]; anomalies_complete: boolean }
type Result = { criteria: { months: number; snapshot_days: number; cpu_threshold: number; extensions: boolean }; cost: Cost; region_cost: Cost; findings: Finding[]; inventory: Inventory[]; governance: Governance | null; warnings: string[]; observed: string; regions: string[]; ce_attempts: number; aws_attempts: number }
const initial: Status = { state: 'disconnected', connection_available: false }
const nav = ['Overview', 'Findings', 'Inventory', 'Governance', 'Learn', 'Connection'] as const
type Page = typeof nav[number]
const symbols = ['◫', '◇', '▤', '◈', '▧', '⚙']

async function api<T>(path: string, csrf?: string, body?: unknown): Promise<T> {
  const response = await fetch('/api/' + path, body === undefined ? { cache: 'no-store' } : { method: 'POST', headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) }, body: JSON.stringify(body) })
  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    throw new Error(typeof error.detail === 'string' ? error.detail : 'Request failed. Try again.')
  }
  return response.json()
}

function Panel({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return <section className="panel"><div className="panel-title"><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{children}</section>
}

function Empty({ children }: { children: React.ReactNode }) { return <div className="empty"><span className="empty-icon">◫</span><p>{children}</p></div> }

function CostView({ cost, title }: { cost: Cost; title: string }) {
  const all = summary(cost)
  const maxFor = (currency: string) => Math.max(1, ...all.filter(x => x.currency === currency).map(x => Math.abs(Number(x.amount))))
  return <Panel title={title} subtitle={cost.start + ' to ' + cost.end + ' (end exclusive) · ' + cost.metric}>
    {!cost.complete && <p className="warning">Incomplete billing response. Amounts may omit charges.</p>}
    {!all.length ? <Empty>No billing amounts returned.</Empty> : <div className="bars">{all.map((row) => <div className="bar-row" key={row.label + row.currency}><span>{row.label} <small>{row.currency}</small></span><div className="track"><div className={Number(row.amount) < 0 ? 'negative bar' : 'bar'} style={{ width: Math.abs(Number(row.amount)) / maxFor(row.currency) * 100 + '%' }} /></div><strong>{money(row.amount, row.currency)}</strong>{row.estimated && <small>Estimated</small>}</div>)}</div>}
    {cost.periods.length > 0 && <details open><summary>Monthly breakdown</summary>{cost.periods.map(p => <div key={p.start} className="period"><h3>{p.start.slice(0, 7)} {p.estimated ? '· Estimated' : ''}</h3>{Object.entries(p.totals).map(([unit, value]) => <p key={unit}>{money(value, unit)}</p>)}{p.groups.map(g => <div className="line" key={g.name + g.currency}><span>{g.name}</span><span>{money(g.amount, g.currency)}</span></div>)}</div>)}</details>}
  </Panel>
}

function App() {
  const [status, setStatus] = useState<Status>(initial)
  const [result, setResult] = useState<Result | null>(null)
  const [page, setPage] = useState<Page>('Overview')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [arn, setArn] = useState('')
  const [regions, setRegions] = useState<string[]>([])
  const [consent, setConsent] = useState(false)
  const [extensions, setExtensions] = useState(false)
  const [months, setMonths] = useState(6)
  const [snapshotDays, setSnapshotDays] = useState(90)
  const [cpu, setCpu] = useState(5)
  const [filter, setFilter] = useState('')
  const [regionFilter, setRegionFilter] = useState('')
  const [ready, setReady] = useState(false)
  const [mobile, setMobile] = useState(false)
  const generation = useRef(0)

  function applyStatus(s: Status) {
    setStatus(s)
    if (s.state !== 'connected') setResult(null)
    else setRegions(s.regions?.includes('us-east-1') ? ['us-east-1'] : s.regions?.slice(0, 1) ?? [])
  }

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const s = await api<Status>('connect/status')
        if (!active) return
        applyStatus(s)
        if (s.state === 'connected') {
          const data = await api<{ result: Result | null }>('audits/current')
          if (active) setResult(data.result)
        }
      } catch (err) { if (active) setError(String(err)) }
      finally { if (active) setReady(true) }
    }
    void load()
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (status.state !== 'connected') return
    const timer = window.setInterval(async () => {
      if (busy) return
      try {
        const s = await api<Status>('connect/status')
        if (s.state !== 'connected') { applyStatus(s); setError('Your session expired. Connect again to continue.') }
      } catch { setResult(null); setStatus(initial); setError('Session status unavailable.') }
    }, 15000)
    return () => window.clearInterval(timer)
  }, [status.state, busy])

  async function action(work: () => Promise<void>) {
    setBusy(true); setError('')
    try { await work() }
    catch (err) { setError(err instanceof Error ? err.message : String(err)); try { const s = await api<Status>('connect/status'); if (s.state !== 'connected') applyStatus(s) } catch { setResult(null); setStatus(initial) } }
    finally { setBusy(false) }
  }
  const connected = status.state === 'connected'
  const start = () => action(async () => { applyStatus(await api<Status>('connect/start', status.csrf, {})); setPage('Connection') })
  const disconnect = () => { generation.current++; void action(async () => { await api('connect/disconnect', status.csrf, {}); applyStatus(await api<Status>('connect/status')); setArn(''); setConsent(false); setPage('Overview') }) }
  const verify = () => action(async () => { applyStatus(await api<Status>('connect/verify', status.csrf, { role_arn: arn })); setArn(''); setPage('Overview') })
  const run = () => action(async () => { setConsent(false); const attempt = generation.current; const data = await api<Result>('audits', status.csrf, { regions, consent: true, extensions, months, snapshot_days: snapshotDays, cpu_threshold: cpu }); if (attempt === generation.current) setResult(data) })
  const findings = result?.findings.filter(f => (!filter || f.kind === filter) && (!regionFilter || f.region === regionFilter)) ?? []
  const current = result?.cost.periods.find(p => p.start.slice(0, 7) === new Date().toISOString().slice(0, 7))
  const previousDate = new Date(); previousDate.setUTCDate(1); previousDate.setUTCMonth(previousDate.getUTCMonth() - 1)
  const previous = result?.cost.periods.find(p => p.start.slice(0, 7) === previousDate.toISOString().slice(0, 7))
  const spend = (period: typeof current) => period && Object.keys(period.totals).length ? Object.entries(period.totals).map(([unit, value]) => money(value, unit)).join(' · ') : '—'
  return <div className="layout">
    <aside className={mobile ? 'sidebar open' : 'sidebar'}>
      <div className="brand"><span className="logo"><i/><i/><i/></span><div>CloudOptix<small>AWS cost intelligence</small></div></div>
      <nav aria-label="Main navigation">{nav.map((n, i) => <button key={n} className={page === n ? 'nav active' : 'nav'} onClick={() => { setPage(n); setMobile(false) }}><span aria-hidden="true">{symbols[i]}</span>{n}</button>)}</nav>
      <div className="sidebar-footer"><span className="dot"/> Session-only workspace <p>Read-only AWS access</p></div>
    </aside>
    <main><header className="top"><button className="mobile" aria-label="Open navigation" onClick={() => setMobile(!mobile)}>☰</button><span>Workspace <span className="slash">/</span> {page}</span><div className={'status ' + (connected ? 'green' : '')}><span className="dot"/>{connected ? 'Connected' : 'Disconnected'}</div></header>
      <div className="content">
        <div className="page-heading"><div><h1>{page === 'Overview' ? 'Cost overview' : page}</h1><p>{page === 'Overview' ? 'Understand AWS spend and identify resources worth reviewing.' : page === 'Connection' ? 'Manage temporary access to your AWS account.' : page === 'Learn' ? 'Practical guidance for responsible cloud cost management.' : 'Review the data from your current audit.'}</p></div>{connected && <button className="secondary" onClick={disconnect}>Disconnect</button>}</div>
        {error && <div role="alert" className="warning">{error}</div>}
        {!ready && <p role="status">Loading session…</p>}
        {busy && <p role="status" className="notice">Working… You can disconnect from the current session.</p>}
        {page === 'Overview' && <>
          {!connected && <div className="welcome"><div><span className="eyebrow">AWS FINOPS WORKSPACE</span><h2>Connect your AWS account</h2><p>Bring your own billing and inventory into one private, temporary workspace. Review actual spend and uncover potential waste with read-only access.</p><button className="primary" onClick={() => setPage('Connection')}>Set up connection <span>→</span></button></div><div className="illustration" aria-hidden="true"><div className="orbit one"/><div className="orbit two"/><div className="center-mark"><span>⌁</span><small>READ ONLY</small></div><div className="sat a">AWS</div><div className="sat b">STS</div><div className="sat c">IAM</div></div></div>}
          <div className="metrics"><div className="metric"><span>Current month spend</span><strong>{spend(current)}</strong><small>{current?.estimated ? 'AWS estimated · ' : ''}{result && !result.cost.complete ? 'Incomplete' : 'Unblended cost'}</small></div><div className="metric"><span>Previous month spend</span><strong>{spend(previous)}</strong><small>{previous?.estimated ? 'AWS estimated' : 'Unblended cost'}</small></div><div className="metric"><span>Review findings</span><strong>{result ? result.findings.length : '—'}</strong><small>Potential opportunities</small></div><div className="metric"><span>Potential savings</span><strong className="small-value">Not estimated</strong><small>Requires pricing and usage review</small></div></div>
          {connected && <Panel title="Run account audit" subtitle={'Account ' + status.account + ' · Temporary credentials expire ' + (status.expires_at ? new Date(status.expires_at).toLocaleTimeString() : '')}>
            <div className="form-grid"><label>Regions (up to two)<select multiple size={4} value={regions} onChange={e => setRegions(Array.from(e.target.selectedOptions, o => o.value).slice(0, 2))}>{status.regions?.map(r => <option key={r}>{r}</option>)}</select></label><div><label>Months<select value={months} onChange={e => setMonths(Number(e.target.value))}>{[2,3,4,5,6].map(m => <option key={m}>{m}</option>)}</select></label><label>Snapshot age (days)<input type="number" min={30} max={3650} value={snapshotDays} onChange={e => setSnapshotDays(Number(e.target.value))}/></label><label>CPU threshold (%)<input type="number" min={1} max={20} value={cpu} onChange={e => setCpu(Number(e.target.value))}/></label></div></div>
            <label className="check"><input type="checkbox" checked={extensions} onChange={e => setExtensions(e.target.checked)}/> Include extended inventory and budgets/anomalies</label><p className="muted">Up to 5 Cost Explorer attempts (illustrative $0.05 for primary-view cost requests); other AWS API charges may apply. RAM limits reset on restart.</p><label className="check"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)}/> I consent to the requested AWS calls and possible charges.</label><button className="primary" disabled={!consent || busy || !regions.length} onClick={run}>Run audit</button>
          </Panel>}
          {result && <><p className="muted">Observed {new Date(result.observed).toLocaleString()} · {result.ce_attempts} CE attempts · {result.aws_attempts} total audit attempts · {result.regions.join(', ')} · Snapshot age ≥ {result.criteria.snapshot_days} days · CPU &lt; {result.criteria.cpu_threshold}%</p>{result.warnings.length > 0 && <details className="warning"><summary>{result.warnings.length} incomplete or unavailable checks</summary><ul>{result.warnings.map((w,i) => <li key={i}>{w}</li>)}</ul></details>}</>}
          <div className="two">{result ? <><CostView cost={result.cost} title="Monthly spend & service breakdown"/><CostView cost={result.region_cost} title="Monthly spend & billing regions"/></> : <><Panel title="Monthly spend" subtitle="Up to six months of Cost Explorer data"><Empty>Connect and run an audit to see actual billing data.</Empty></Panel><Panel title="Cost by service" subtitle="Unblended cost · account-wide"><Empty>No service breakdown available yet.</Empty></Panel></>}</div>
          <Panel title="What CloudOptix reviews" subtitle="Four evidence-based resource checks"><div className="checks">{[['EBS','Unattached volumes'],['EIP','Unassociated addresses'],['EBS','Aged snapshots'],['EC2','Low CPU instances']].map(([tag,name],i) => <div key={name}><span className="resource-icon">{tag}</span><strong>{name}</strong><small>{['Observed attachment state','Observed association state','Creation age and retention','Seven-day CPU history'][i]}</small></div>)}</div></Panel>
        </>}
        {page === 'Connection' && <Panel title={connected ? 'Connected account' : 'Connect with a read-only IAM role'} subtitle="Temporary access through AWS STS">
          {connected ? <><p>Account: {status.account}</p><p>Enabled regions: {status.regions?.join(', ')}</p><button className="secondary" onClick={disconnect}>Disconnect</button></> : <><ol className="steps"><li><strong>Review access and privacy</strong><p>The role reads billing, selected resource metadata and CPU metrics. Audit requests may incur AWS charges. Session results remain in server RAM and expire after 15 minutes idle or credential expiry, up to 60 minutes absolute.</p></li><li><strong>Generate a session-specific role template</strong><p>Use a CloudFormation stack in your AWS console. You control role creation and removal.</p>{status.state !== 'pending' ? <button className="primary" disabled={!status.connection_available || busy} onClick={start}>Generate role template</button> : <><a className="primary button-link" href="/api/template" download>Download YAML template</a><p className="muted">Upload the template in CloudFormation → Create stack → With new resources → Upload a template file. Acknowledge named IAM resources, then use the RoleArn output after creation completes.</p></>}</li><li><strong>Verify your role</strong><p>Paste the RoleArn output. Verification checks the exact role trust and reads your enabled regions. No visitor keys are required.</p><form onSubmit={e => { e.preventDefault(); void verify() }}><label>Role ARN<input value={arn} placeholder="arn:aws:iam::123456789012:role/cloudoptix/CloudOptixReadOnly" onChange={e => setArn(e.target.value)} disabled={status.state !== 'pending'}/></label><button className="primary" type="submit" disabled={status.state !== 'pending' || !arn || busy}>Verify and connect</button></form></li></ol>{status.state === 'pending' && <button className="secondary" onClick={disconnect}>Cancel connection</button>}{!status.connection_available && <div className="notice">Live connection is disabled. An approved temporary platform identity, HTTPS and pilot account allowlist are required.</div>}</>}
          <p className="muted">After disconnecting, remove the stack from your AWS Console when you no longer need CloudOptix access. Existing STS credentials may remain valid until their expiry; CloudOptix discards its access on disconnect.</p>
        </Panel>}
        {page === 'Findings' && <Panel title="Review findings" subtitle="Opportunity indicators require human validation. Savings are not estimated.">{!result ? <Empty>Run an audit to see findings.</Empty> : <><div className="filters"><label>Resource check<select value={filter} onChange={e => setFilter(e.target.value)}><option value="">All checks</option>{[...new Set(result.findings.map(f => f.kind))].map(k => <option key={k}>{k}</option>)}</select></label><label>Region<select value={regionFilter} onChange={e => setRegionFilter(e.target.value)}><option value="">All regions</option>{result.regions.map(r => <option key={r}>{r}</option>)}</select></label><a className="secondary button-link" href="/api/audits/current/export.csv" download>Export all CSV</a></div>{result.warnings.length > 0 && <p className="warning">Some checks were incomplete. See audit warnings on Overview.</p>}{!findings.length ? <Empty>No matching findings observed.</Empty> : <div className="table-wrap"><table><thead><tr>{['Check / resource','Region','State and evidence','Review','Last observed','Savings'].map(h => <th key={h}>{h}</th>)}</tr></thead><tbody>{findings.map(f => <tr key={f.kind + f.region + f.resource}><td><strong>{f.kind}</strong><small>{f.resource}</small></td><td>{f.region}</td><td>{f.state}<small>{f.evidence}</small></td><td>{f.review}</td><td>{new Date(f.observed).toLocaleString()}</td><td>{f.savings}</td></tr>)}</tbody></table></div>}</>}</Panel>}
        {page === 'Inventory' && <Panel title="Resource inventory" subtitle="Counts observed in the selected regions. Partial counts are lower bounds.">{!result ? <Empty>Run an audit to see inventory.</Empty> : <div className="table-wrap"><table><thead><tr><th>Resource</th><th>Region</th><th>Observed count</th><th>Coverage</th></tr></thead><tbody>{result.inventory.map(i => <tr key={i.kind+i.region}><td>{i.kind}</td><td>{i.region}</td><td>{i.count ?? 'Unavailable'}</td><td>{i.complete ? 'Complete' : 'Incomplete'}</td></tr>)}</tbody></table></div>}</Panel>}
        {page === 'Governance' && <><Panel title="Existing AWS budgets" subtitle="Read-only budget configuration and actual usage">{!result?.governance ? <Empty>Include governance in your next audit.</Empty> : <>{!result.governance.budgets_complete && <p className="warning">Budget data incomplete or unavailable.</p>}{result.governance.budgets.length ? result.governance.budgets.map(b => <div className="line" key={b.name}><span>{b.name} · {b.type} · {b.time_unit}</span><span>{b.actual ? b.actual.Amount + ' ' + b.actual.Unit : 'Unknown'} / {b.limit ? b.limit.Amount + ' ' + b.limit.Unit : 'Unknown'}</span></div>) : <Empty>No budgets returned.</Empty>}</>}</Panel><Panel title="Cost anomalies" subtitle="Last 30 days">{!result?.governance ? <Empty>No anomaly query has run.</Empty> : <>{!result.governance.anomalies_complete && <p className="warning">Anomaly data incomplete or unavailable.</p>}{result.governance.anomalies.length ? result.governance.anomalies.map(a => <div className="line" key={a.id}><span>{a.start} – {a.end}</span><span>Impact: {a.impact ?? 'Unknown'}</span></div>) : <Empty>No anomalies returned.</Empty>}</>}</Panel><Panel title="Configure alerts in AWS"><p>Open Billing and Cost Management → Budgets, choose Create budget, choose a cost threshold and your notification recipients. For anomalies, configure a monitor and alert subscription in Cost Anomaly Detection. Review pricing and thresholds. Alerts do not impose a spending cap.</p></Panel></>}
        {page === 'Learn' && <><Panel title="Understand your bill"><p>Unblended cost reports charges before blended averages. Current-month amounts may be estimated and can change as AWS updates billing. Compare complete months in the same currency.</p></Panel><Panel title="Read-only AWS access"><p>STS AssumeRole issues temporary credentials when the exact trusted principal and external ID match. The role has a limited set of read permissions. Inspect metadata with your own approved CLI profile:</p><pre>aws sts get-caller-identity --profile YOUR_PROFILE<br/>aws ec2 describe-volumes --region us-east-1 --profile YOUR_PROFILE<br/>aws ec2 describe-addresses --region us-east-1 --profile YOUR_PROFILE</pre></Panel><Panel title="Review before cleanup"><p>Verify retention policies, owners, recovery dependencies and workload requirements. Low CPU can coexist with high memory or network usage. Never delete based solely on an audit finding.</p></Panel></>}
        <footer>CloudOptix · Session data stays in memory · AWS read-only integration</footer>
      </div>
    </main>
  </div>
}

createRoot(document.getElementById('root')!).render(<App />)

