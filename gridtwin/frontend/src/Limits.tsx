import { useEffect, useState } from 'react'
import { api, can, fmtVal, type Role } from './api'
import { Empty } from './ui'

const num = (s: string) => (s.trim() === '' ? null : Number(s))
const str = (v: number | null | undefined) => (v === null || v === undefined ? '' : String(v))

function limitState(value: unknown, min: number | null, max: number | null, quality?: string) {
  if (typeof value !== 'number' || quality === 'STALE' || quality === 'INVALID') return 'unknown'
  if (max !== null && value > max) return 'alarm'
  if (min !== null && value < min) return 'warning'
  return 'ok'
}

export function LimitBadge({ s }: { s: string }) {
  const m: Record<string, [string, string, string]> = {
    alarm: ['s-critical', '✖', 'Alarm (above max)'], warning: ['s-warning', '▲', 'Warning (below min)'],
    ok: ['s-normal', '●', 'Within limits'], unknown: ['s-stale', '?', 'Unknown (no fresh data)'], none: ['s-unconf', '○', 'No limits set'],
  }
  const [c, i, t] = m[s] || m.none
  return <span className={`badge ${c}`}><i aria-hidden>{i}</i>{t}</span>
}

/** One editable min/max row. Above max raises an alarm; below min raises a warning. */
function LimitRow({ assetId, p, role, onSaved, showAsset }: { assetId: string; p: any; role?: Role; onSaved: () => void; showAsset?: string }) {
  const [mn, setMn] = useState(str(p.limit?.min))
  const [mx, setMx] = useState(str(p.limit?.max))
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { setMn(str(p.limit?.min)); setMx(str(p.limit?.max)) }, [p.limit?.min, p.limit?.max])
  const edit = can(role, 'limits')
  const l = p.latest
  const dirty = mn !== str(p.limit?.min) || mx !== str(p.limit?.max)
  const st = p.limit ? limitState(l?.value, p.limit.min, p.limit.max, l?.quality) : 'none'
  const save = async () => {
    const a = num(mn), b = num(mx)
    if ((a !== null && isNaN(a)) || (b !== null && isNaN(b))) return setMsg('Enter numbers only')
    if (a === null && b === null) return setMsg('Enter a min, a max or both')
    if (a !== null && b !== null && a >= b) return setMsg('Min must be lower than max')
    setBusy(true); setMsg('')
    try { await api('/api/limits', { method: 'PUT', body: { asset_id: assetId, parameter_id: p.parameter_id, component: p.component || '', min: a, max: b } }); onSaved(); setMsg('Saved') }
    catch (e: any) { setMsg(e.message) } finally { setBusy(false) }
  }
  const remove = async () => {
    setBusy(true)
    try { await api(`/api/limits/${encodeURIComponent(p.limit.tag_id)}`, { method: 'DELETE' }); setMn(''); setMx(''); onSaved(); setMsg('Removed') }
    catch (e: any) { setMsg(e.message) } finally { setBusy(false) }
  }
  return (
    <tr>
      {showAsset !== undefined && <td>{showAsset}</td>}
      <td><span className="pid">{p.parameter_id}</span> {p.name}</td>
      <td className="n">{l ? (l.quality === 'STALE' ? <span className="muted">unknown</span> : fmtVal(l.value, l.unit)) : <span className="muted">no data</span>}</td>
      <td><input className="lim" type="number" step="any" value={mn} disabled={!edit || busy} placeholder="–" aria-label={`Min for ${p.name}`} onChange={e => setMn(e.target.value)} /></td>
      <td><input className="lim" type="number" step="any" value={mx} disabled={!edit || busy} placeholder="–" aria-label={`Max for ${p.name}`} onChange={e => setMx(e.target.value)} /></td>
      <td><LimitBadge s={st} />{msg && <div className={`small ${msg === 'Saved' || msg === 'Removed' ? 'note' : 'err'}`}>{msg}</div>}</td>
      {edit && <td className="row">
        <button className="pri" disabled={!dirty || busy} onClick={save}>Save</button>
        {p.limit && <button disabled={busy} onClick={remove}>Remove</button>}
      </td>}
    </tr>
  )
}

function LimitTable({ rows, role, onSaved, withAsset }: { rows: { assetId: string; p: any; assetName?: string }[]; role?: Role; onSaved: () => void; withAsset?: boolean }) {
  return (
    <table className="tbl limits">
      <thead><tr>{withAsset && <th>Component</th>}<th>Parameter</th><th className="n">Value</th><th>Min → warning</th><th>Max → alarm</th><th>Limit status</th>{can(role, 'limits') && <th></th>}</tr></thead>
      <tbody>{rows.map(r => <LimitRow key={r.assetId + r.p.parameter_id + (r.p.component || '')} assetId={r.assetId} p={r.p} role={role} onSaved={onSaved} showAsset={withAsset ? r.assetName : undefined} />)}</tbody>
    </table>
  )
}

const RULE = <p className="small muted">Value <b>above max</b> for {4} s → <b className="s-critical-txt">alarm</b> (critical). Value <b>below min</b> → <b className="s-warning-txt">warning</b>. Leave a box empty for no limit on that side. Alarms appear in the Alarm console; stale data never clears them. Every change is recorded in the audit log.</p>
const NO_EDIT = <p className="small muted">You can view limits. Ask an administrator to set them, or to give your account the engineer, approver or administrator role.</p>

/** Drawer: limits for every measured value of one component. */
export function LimitsEditor({ asset, role, onSaved }: { asset: any; role?: Role; onSaved: () => void }) {
  const rows = asset.params.filter((p: any) => p.configured && p.data_type !== 'state')
  return (
    <div className="card">
      <h3>Alarm limits — {asset.name}</h3>
      {RULE}
      {!can(role, 'limits') && NO_EDIT}
      {rows.length === 0 ? <Empty>This component has no measured values to limit.</Empty> :
        <LimitTable rows={rows.map((p: any) => ({ assetId: asset.asset_id, p }))} role={role} onSaved={onSaved} />}
    </div>
  )
}

/** Diagnostics page: pick any component, set its limits, and see every limit in force. */
export function LimitsOverview({ role, tick, onAsset }: { role?: Role; tick: number; onAsset: (id: string) => void }) {
  const [assets, setAssets] = useState<any[]>([])
  const [pick, setPick] = useState('')
  const [asset, setAsset] = useState<any>(null)
  const [all, setAll] = useState<any[] | null>(null)
  const [n, setN] = useState(0)
  useEffect(() => { api('/api/assets').then((r: any[]) => setAssets(r.filter(a => a.status !== 'unconfigured'))) }, [])
  useEffect(() => { api('/api/limits').then(setAll) }, [tick, n])
  useEffect(() => { if (pick) api(`/api/assets/${encodeURIComponent(pick)}`).then(setAsset); else setAsset(null) }, [pick, tick, n])
  return (
    <section className="card">
      <h2>Component alarm limits</h2>
      {RULE}
      {!can(role, 'limits') && NO_EDIT}
      <label className="row small" style={{ margin: '8px 0' }}>Component
        <select value={pick} onChange={e => setPick(e.target.value)} style={{ flex: 1, maxWidth: 420 }}>
          <option value="">Choose a component to set its limits…</option>
          {assets.map(a => <option key={a.asset_id} value={a.asset_id}>{a.asset_id} — {a.name}</option>)}
        </select>
        {pick && <button onClick={() => onAsset(pick)}>Open component</button>}
      </label>
      {asset && asset.asset_id === pick && <LimitTable rows={asset.params.filter((p: any) => p.configured && p.data_type !== 'state').map((p: any) => ({ assetId: asset.asset_id, p }))} role={role} onSaved={() => setN(n + 1)} />}
      <h4>Limits in force ({all?.length ?? 0})</h4>
      {all === null ? <p className="muted">Loading…</p> : all.length === 0 ? <Empty>No limits set yet. Choose a component above and enter a min and max.</Empty> :
        <LimitTable withAsset role={role} onSaved={() => setN(n + 1)}
          rows={all.map(r => ({ assetId: r.asset_id, assetName: `${r.asset_id} ${r.asset_name}`, p: { parameter_id: r.parameter_id, name: r.name + (r.component ? ` — ${r.component}` : ''), component: r.component, latest: r.latest, limit: r } }))} />}
    </section>
  )
}
