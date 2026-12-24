import { Fragment, useEffect, useState } from 'react'
import { api, can, fmtDateTime, fmtUtc, type Alert, type Role } from '../api'
import { Empty, SevBadge } from '../ui'

const RANK: Record<string, number> = { critical: 3, abnormal: 2, warning: 1 }

export function Alarms({ role, live, onAsset }: { role?: Role; live: number; onAsset: (id: string) => void }) {
  const [rows, setRows] = useState<Alert[] | null>(null)
  const [f, setF] = useState({ severity: '', state: '', category: '', asset_id: '', include_closed: false })
  const [sort, setSort] = useState<'severity' | 'time'>('severity')
  const [open, setOpen] = useState<number | null>(null)
  const [events, setEvents] = useState<any[]>([])
  const [comment, setComment] = useState('')
  const [msg, setMsg] = useState('')
  const [n, setN] = useState(0)
  const load = () => {
    const p = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== '' && v !== false).map(([k, v]) => [k, String(v)]))
    api<Alert[]>('/api/alerts?' + p).then(setRows)
  }
  useEffect(load, [f, live, n])
  useEffect(() => { if (open) api(`/api/alerts/${open}/events`).then(setEvents) }, [open, live, n])
  const act = async (id: number, action: string) => {
    setMsg('')
    try { await api(`/api/alerts/${id}/transition`, { body: { action, comment } }); setComment(''); setN(n + 1) }
    catch (e: any) { setMsg(e.message) }
  }
  const sorted = [...(rows || [])].sort((a, b) => sort === 'time' ? b.raised_at - a.raised_at :
    (b.active - a.active) || (RANK[b.severity] - RANK[a.severity]) || (b.raised_at - a.raised_at))
  const set = (k: string, v: any) => setF({ ...f, [k]: v })
  return (
    <div className="page">
      <h1>Alarm console</h1>
      <p className="lede">Lifecycle: raised → acknowledged → investigating → closed, with an immutable history. Stale data never clears an alarm; a cleared condition stays open until a person closes it. Thresholds: simulated demo profile, not engineer-approved.</p>
      <div className="row wrap filters">
        <select value={f.severity} onChange={e => set('severity', e.target.value)} aria-label="Severity"><option value="">All severities</option><option value="critical">Critical</option><option value="abnormal">Attention</option><option value="warning">Warning</option></select>
        <select value={f.state} onChange={e => set('state', e.target.value)} aria-label="State"><option value="">All states</option>{['raised', 'acknowledged', 'investigating', 'closed'].map(s => <option key={s}>{s}</option>)}</select>
        <select value={f.category} onChange={e => set('category', e.target.value)} aria-label="Category"><option value="">All categories</option>{['protection', 'threshold', 'equipment', 'data_quality'].map(s => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}</select>
        <input placeholder="Asset id" value={f.asset_id} onChange={e => set('asset_id', e.target.value.toUpperCase())} aria-label="Asset id" style={{ width: 110 }} />
        <label className="small"><input type="checkbox" checked={f.include_closed} onChange={e => set('include_closed', e.target.checked)} /> include closed</label>
        <span className="spacer" />
        <label className="small">Sort <select value={sort} onChange={e => setSort(e.target.value as any)}><option value="severity">by severity</option><option value="time">by time</option></select></label>
      </div>
      {msg && <p className="err">{msg}</p>}
      {rows === null ? <p className="muted">Loading…</p> : sorted.length === 0 ? <Empty>No alarms match. Start a scenario in Admin → Simulation to replay a trip, a high temperature or a gas-density warning.</Empty> :
        <table className="tbl alarms">
          <thead><tr><th>Severity</th><th>Raised</th><th>Asset</th><th>Alarm</th><th>State</th><th>Condition</th><th></th></tr></thead>
          <tbody>
            {sorted.map(a => (
              <Fragment key={a.alert_id}>
                <tr className={`click ${a.active ? '' : 'dim'}`} onClick={() => setOpen(open === a.alert_id ? null : a.alert_id)}>
                  <td><SevBadge s={a.severity} /></td>
                  <td className="small" title={fmtUtc(a.raised_at)}>{fmtDateTime(a.raised_at)}</td>
                  <td><a href="#" onClick={e => { e.preventDefault(); e.stopPropagation(); onAsset(a.asset_id) }}>{a.asset_id}</a></td>
                  <td>{a.title}{a.count > 1 && <span className="chip">×{a.count}</span>}{a.correlation_id && <span className="chip" title="Correlated with an earlier alarm on the same asset or source">linked #{a.correlation_id}</span>}<div className="small muted">{a.category.replace('_', ' ')} · {a.rule_id} · {a.rule_version}</div></td>
                  <td>{a.state}</td>
                  <td>{a.active ? <b>active</b> : 'cleared'}{a.stale ? <span className="q q-stale" style={{ marginLeft: 6 }}>DATA STALE</span> : null}</td>
                  <td>{a.state === 'raised' && can(role, 'acknowledge') && <button onClick={e => { e.stopPropagation(); act(a.alert_id, 'acknowledge') }}>Acknowledge</button>}</td>
                </tr>
                {open === a.alert_id && (
                  <tr className="detail"><td colSpan={7}>
                    <div className="cols2">
                      <div>
                        <h4>Evidence at raise</h4>
                        <pre className="small">{JSON.stringify(a.evidence, null, 2)}</pre>
                        <p className="small muted">Tag {a.tag_id} · simulated · original event time kept</p>
                      </div>
                      <div>
                        <h4>History (append-only)</h4>
                        <ul className="list small">{events.map(e => <li key={e.id}><b>{e.action}</b> · {e.actor} · {fmtDateTime(e.at)}{e.comment && ` — ${e.comment}`}</li>)}</ul>
                        {can(role, 'comment') && a.state !== 'closed' && <>
                          <textarea rows={2} placeholder="Comment / escalation / closure note" value={comment} onChange={e => setComment(e.target.value)} aria-label="Alarm comment" />
                          <div className="row wrap">
                            <button onClick={() => act(a.alert_id, 'comment')} disabled={!comment.trim()}>Add comment</button>
                            {can(role, 'investigate') && a.state !== 'investigating' && <button onClick={() => act(a.alert_id, 'investigate')}>Start investigation</button>}
                            {can(role, 'close') && <button onClick={() => act(a.alert_id, 'close')} title="Needs a comment; only when the condition has cleared">Close</button>}
                          </div></>}
                      </div>
                    </div>
                  </td></tr>)}
              </Fragment>))}
          </tbody>
        </table>}
    </div>
  )
}
