import { useEffect, useState } from 'react'
import { api, can, fmtDateTime, type Role } from '../api'
import { Empty } from '../ui'

export function Catalogue() {
  const [rows, setRows] = useState<any[] | null>(null)
  const [f, setF] = useState({ pri: '', scope: '', q: '' })
  useEffect(() => { api('/api/catalogue').then(setRows) }, [])
  if (!rows) return <div className="page"><p className="muted">Loading…</p></div>
  const c = (k: string, v: string) => rows.filter(r => r[k] === v).length
  const shown = rows.filter(r => (!f.pri || r.priority === f.pri) && (!f.scope || r.scope === f.scope) && (!f.q || r.name.toLowerCase().includes(f.q.toLowerCase()) || r.parameter_id.includes(f.q.toUpperCase())))
  return (
    <div className="page">
      <h1>Parameter catalogue</h1>
      <p className="lede">{rows.length} parameter types: {c('priority', 'P1')} P1 critical, {c('priority', 'P2')} P2 important, {c('priority', 'P3')} P3 normal IoT. {c('scope', 'mvp')} are live in this MVP, {c('scope', 'iot_demo')} optional IoT demo types; the rest are defined but <b>not configured</b>. Parameter types, not installed sensors.</p>
      <div className="row wrap filters">
        <select value={f.pri} onChange={e => setF({ ...f, pri: e.target.value })} aria-label="Priority"><option value="">All priorities</option><option>P1</option><option>P2</option><option>P3</option></select>
        <select value={f.scope} onChange={e => setF({ ...f, scope: e.target.value })} aria-label="Scope"><option value="">All scopes</option><option value="mvp">MVP (simulated)</option><option value="iot_demo">IoT demo</option><option value="not_configured">Not configured</option></select>
        <input placeholder="Search" value={f.q} onChange={e => setF({ ...f, q: e.target.value })} aria-label="Search parameters" />
      </div>
      <table className="tbl small">
        <thead><tr><th>ID</th><th>Parameter</th><th>Priority</th><th>Asset classes</th><th>Unit / states</th><th>Preferred source</th><th>Capture</th><th>Scope</th><th className="n">Assets</th><th className="n">Tags live</th></tr></thead>
        <tbody>{shown.map(r => (
          <tr key={r.parameter_id} className={r.configured ? '' : 'dim'}>
            <td className="pid">{r.parameter_id}</td><td>{r.name}</td><td><span className={`pri ${r.priority}`}>{r.priority}</span></td>
            <td>{r.asset_classes.join(', ')}</td><td>{r.states ? r.states.join(' / ') : r.unit}</td><td>{r.source_type}</td><td>{r.cadence}</td>
            <td>{r.scope === 'mvp' ? 'MVP' : r.scope === 'iot_demo' ? 'IoT demo' : 'not configured'}</td><td className="n">{r.asset_count}</td><td className="n">{r.tag_count}</td>
          </tr>))}</tbody>
      </table>
    </div>
  )
}

export function Documents({ role }: { role?: Role }) {
  const [rows, setRows] = useState<any[] | null>(null)
  useEffect(() => { api('/api/documents').then(setRows) }, [])
  return (
    <div className="page">
      <h1>Document library</h1>
      <p className="lede">The copilot retrieves only released, current revisions that apply to the selected equipment and that your role may see. Superseded and draft revisions are kept for history but excluded. No OEM manuals are connected in this demo; DEMO documents are illustrative only.</p>
      {!rows ? <p className="muted">Loading…</p> : rows.length === 0 ? <Empty>No documents.</Empty> :
        <table className="tbl">
          <thead><tr><th>Document</th><th>Rev</th><th>State</th><th>Effective</th><th>Classes</th><th>Copilot use</th></tr></thead>
          <tbody>{rows.map(d => (
            <tr key={d.doc_id + d.revision} className={d.is_current && d.accessible ? '' : 'dim'}>
              <td><b>{d.doc_id}</b> {d.title}<div className="small muted">{d.sections.join(' · ')}</div></td>
              <td>{d.revision}</td><td>{d.approval_state}</td><td>{d.effective_date}</td><td>{d.asset_classes.join(', ')}</td>
              <td className="small">{!d.accessible ? `not permitted for ${role}` : d.is_current ? 'retrievable' : 'excluded (not current release)'}</td>
            </tr>))}</tbody>
        </table>}
    </div>
  )
}

export function Work({ role, tick, onAsset }: { role?: Role; tick: number; onAsset: (id: string) => void }) {
  const [rows, setRows] = useState<any[] | null>(null)
  const [comment, setComment] = useState<Record<number, string>>({})
  const [msg, setMsg] = useState('')
  const [n, setN] = useState(0)
  useEffect(() => { api('/api/work').then(setRows) }, [n, Math.floor(tick / 5)])
  const act = async (id: number, action: string) => {
    setMsg('')
    try { await api(`/api/work/${id}/decision`, { body: { action, comment: comment[id] || '' } }); setN(n + 1) } catch (e: any) { setMsg(e.message) }
  }
  return (
    <div className="page">
      <h1>Maintenance work requests</h1>
      <p className="lede">Drafts are created by maintenance engineers from diagnostics; a safety/engineering approver approves or rejects them. Approval here records the review only — work authorisation and switching follow the site's permit-to-work system.</p>
      {msg && <p className="err">{msg}</p>}
      {!rows ? <p className="muted">Loading…</p> : rows.length === 0 ? <Empty>No work requests yet. Draft one from a diagnostic.</Empty> :
        rows.map(w => (
          <div className="card" key={w.work_id}>
            <div className="row between wrap"><h3>#{w.work_id} {w.title}</h3><span className="tagline">{w.state.toUpperCase()}</span></div>
            <div className="small muted"><a href="#" onClick={e => { e.preventDefault(); onAsset(w.asset_id) }}>{w.asset_id}</a> · drafted by {w.created_by} {fmtDateTime(w.created_at)}{w.reviewer && ` · reviewed by ${w.reviewer} ${fmtDateTime(w.decided_at)}`}</div>
            <p>{w.summary}</p>
            {w.inspection && <p className="small" style={{ whiteSpace: 'pre-wrap' }}><b>Inspection:</b> {w.inspection}</p>}
            {w.decision_comment && <p className="small"><b>Decision note:</b> {w.decision_comment}</p>}
            <details className="small"><summary>Evidence</summary><pre>{JSON.stringify(JSON.parse(w.evidence || 'null'), null, 2)}</pre></details>
            <div className="row wrap">
              {(can(role, 'approve') && w.state === 'submitted') || (role === 'engineer' && ['draft', 'rejected', 'approved'].includes(w.state)) ?
                <input placeholder="Comment" value={comment[w.work_id] || ''} onChange={e => setComment({ ...comment, [w.work_id]: e.target.value })} aria-label="Comment" /> : null}
              {role === 'engineer' && ['draft', 'rejected'].includes(w.state) && <button onClick={() => act(w.work_id, 'submit')}>Submit for review</button>}
              {can(role, 'approve') && w.state === 'submitted' && <><button className="pri" onClick={() => act(w.work_id, 'approve')}>Approve</button><button onClick={() => act(w.work_id, 'reject')}>Reject</button></>}
              {role === 'engineer' && w.state === 'approved' && <button onClick={() => act(w.work_id, 'close')}>Close with findings</button>}
            </div>
          </div>))}
    </div>
  )
}

export function Admin({ role, active }: { role?: Role; active: string[] }) {
  const [meta, setMeta] = useState<any>(null)
  const [ad, setAd] = useState<any>(null)
  const [audit, setAudit] = useState<any[]>([])
  const [msg, setMsg] = useState('')
  const [n, setN] = useState(0)
  useEffect(() => { api('/api/meta').then(setMeta) }, [n])
  useEffect(() => { if (can(role, 'admin')) api('/api/admin/adapters').then(setAd) }, [n, role, active.join()])
  useEffect(() => { if (can(role, 'audit')) api('/api/audit').then(setAudit) }, [n, role])
  const sc = async (name: string, action: string) => {
    setMsg('')
    try { await api('/api/sim/scenario', { body: { name, action } }); setN(n + 1) } catch (e: any) { setMsg(e.message) }
  }
  if (!meta) return <div className="page"><p className="muted">Loading…</p></div>
  return (
    <div className="page">
      <h1>Admin and commissioning</h1>
      <section className="card">
        <h2>Simulation (scenario replay)</h2>
        <p className="small muted">Changes only the simulated signal generator. There are no field-control functions anywhere in this platform.</p>
        {!can(role, 'sim') ? <p className="small">Only administrators can start scenarios.</p> : null}
        {msg && <p className="err">{msg}</p>}
        <table className="tbl">
          <tbody>{Object.entries(meta.scenarios).map(([k, s]: [string, any]) => {
            const on = active.includes(k)
            return <tr key={k}><td><b>{s.name}</b><div className="small muted">{s.detail}</div></td><td>{on ? <b className="on-txt">running</b> : 'off'}</td>
              <td>{can(role, 'sim') && <button className={on ? '' : 'pri'} onClick={() => sc(k, on ? 'stop' : 'start')}>{on ? 'Stop' : 'Start'}</button>}</td></tr>
          })}</tbody>
        </table>
        {can(role, 'sim') && active.length > 0 && <button onClick={() => sc('all', 'stop')}>Stop all scenarios</button>}
      </section>
      {can(role, 'admin') && <UsersAdmin />}
      <section className="card">
        <h2>Configuration</h2>
        <table className="tbl small"><tbody>
          <tr><td>Site</td><td>{meta.site.name}</td></tr>
          <tr><td>Threshold profile</td><td>{meta.threshold_profile.version} — {meta.threshold_profile.note}</td></tr>
          <tr><td>Diagnostic rules</td><td>{meta.diagnostic_rules}</td></tr>
          <tr><td>Copilot model</td><td>{meta.copilot_model} (read-only tools, server-side refusal fallback)</td></tr>
          <tr><td>Ingestion</td><td>{Object.entries(meta.ingest_stats).map(([k, v]) => `${k} ${v}`).join(' · ')}</td></tr>
        </tbody></table>
      </section>
      {ad && <section className="card">
        <h2>Adapters and data quality</h2>
        <table className="tbl small"><thead><tr><th>Adapter</th><th>Protocol</th><th>Write functions</th><th>Status</th><th className="n">Tags</th><th>Quality</th></tr></thead>
          <tbody>{ad.adapters.map((a: any) => <tr key={a.id}><td>{a.id} {a.type}</td><td>{a.protocol}</td><td>{a.write_functions ? 'YES' : 'none'}</td><td>{a.status}</td><td className="n">{a.tags}</td><td>{Object.entries(a.quality).map(([k, v]) => `${k} ${v}`).join(' · ')}</td></tr>)}</tbody></table>
      </section>}
      {can(role, 'audit') && <section className="card">
        <h2>Audit log</h2>
        <table className="tbl small"><thead><tr><th>Time</th><th>User</th><th>Role</th><th>Action</th><th>Target</th><th>Detail</th></tr></thead>
          <tbody>{audit.map(a => <tr key={a.id}><td>{fmtDateTime(a.at)}</td><td>{a.actor}</td><td>{a.role}</td><td>{a.action}</td><td>{a.target}</td><td className="muted">{a.detail}</td></tr>)}</tbody></table>
      </section>}
    </div>
  )
}

function UsersAdmin() {
  const [list, setList] = useState<any[]>([])
  const [roles, setRoles] = useState<Record<string, string>>({})
  const [name, setName] = useState('')
  const [r, setR] = useState('engineer')
  const [msg, setMsg] = useState('')
  const [n, setN] = useState(0)
  const me = JSON.parse(sessionStorage.getItem('gt-user') || '{}').user_id
  useEffect(() => { api('/api/users').then(setList); api('/api/roles').then(setRoles) }, [n])
  const add = async () => {
    setMsg('')
    try { const u = await api('/api/users', { body: { name, role: r } }); setName(''); setN(n + 1); setMsg(`Added ${u.name}`) } catch (e: any) { setMsg(e.message) }
  }
  const del = async (u: any) => {
    if (!confirm(`Remove user ${u.name}? They will be signed out.`)) return
    setMsg('')
    try { await api(`/api/users/${encodeURIComponent(u.user_id)}`, { method: 'DELETE' }); setN(n + 1); setMsg(`Removed ${u.name}`) } catch (e: any) { setMsg(e.message) }
  }
  return (
    <section className="card">
      <h2>Users</h2>
      <p className="small muted">Everyone listed here appears on the sign-in screen. Administrators have full access; other roles get only their own actions. Changes are recorded in the audit log.</p>
      <table className="tbl"><thead><tr><th>Name</th><th>Role</th><th>Added</th><th></th></tr></thead>
        <tbody>{list.map(u => <tr key={u.user_id}><td><b>{u.name}</b>{u.user_id === me && <span className="chip">you</span>}</td><td>{roles[u.role] || u.role}</td>
          <td className="small muted">{fmtDateTime(u.created_at)}{u.created_by && u.created_by !== 'system' ? ` by ${u.created_by}` : ''}</td>
          <td>{u.user_id !== me && <button onClick={() => del(u)}>Remove</button>}</td></tr>)}</tbody></table>
      <div className="row wrap" style={{ marginTop: 10 }}>
        <input placeholder="Name" value={name} maxLength={60} onChange={e => setName(e.target.value)} aria-label="New user name" />
        <select value={r} onChange={e => setR(e.target.value)} aria-label="New user role">{Object.entries(roles).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        <button className="pri" disabled={!name.trim()} onClick={add}>Add user</button>
        {msg && <span className={msg.startsWith('Added') || msg.startsWith('Removed') ? 'note small' : 'err small'}>{msg}</span>}
      </div>
    </section>
  )
}
