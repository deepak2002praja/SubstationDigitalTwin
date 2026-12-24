import { LimitsOverview } from '../Limits'
import { useEffect, useState } from 'react'
import { api, can, fmtDateTime, fmtTime, fmtVal, type Role } from '../api'
import { Empty, Quality } from '../ui'

export function DiagnosticCard({ d, role, compact, onAsset, onChanged }: { d: any; role?: Role; compact?: boolean; onAsset?: (id: string) => void; onChanged?: () => void }) {
  const [comment, setComment] = useState('')
  const [label, setLabel] = useState('')
  const [msg, setMsg] = useState('')
  const review = async (status: string) => {
    try { await api(`/api/diagnostics/${encodeURIComponent(d.key)}/review`, { body: { status, comment, failure_label: label || null } }); setMsg(`Recorded: ${status}`); onChanged?.() }
    catch (e: any) { setMsg(e.message) }
  }
  const draftWork = async () => {
    try {
      const r = await api('/api/work', { body: { asset_id: d.asset_id, title: d.title, severity: 'warning', summary: d.output_to_maintenance,
        evidence: { supporting: d.supporting, contradicting: d.contradicting, missing: d.missing_evidence, rule_version: d.rule_version }, diagnostic_key: d.key,
        inspection: 'Inspection requested per approved work instruction (to be selected by the reviewer).' } })
      setMsg(`Draft work request #${r.work_id} created — it needs review before any work.`)
    } catch (e: any) { setMsg(e.message) }
  }
  const Ev = ({ e }: { e: any }) => (
    <li>{e.text}{e.tag_id && <span className="small muted"> — {e.tag_id}{e.value !== undefined && e.value !== null ? ` = ${fmtVal(e.value, e.unit)}` : ''} {e.quality && <Quality q={e.quality} />}</span>}</li>)
  return (
    <div className="card diag">
      <div className="row between wrap">
        <h3>{d.title}</h3>
        <span className="tagline">{d.status.toUpperCase()} · confidence {d.confidence}</span>
      </div>
      <div className="small muted">
        {onAsset ? <a href="#" onClick={e => { e.preventDefault(); onAsset(d.asset_id) }}>{d.asset_id}</a> : d.asset_id} · {fmtTime(d.at)} · window {d.trend_window_min} min · data quality {d.data_quality} · {d.rule_version}
      </div>
      <p><b>Possible failure modes:</b> {d.failure_modes.join('; ')}. <span className="muted">Alternatives: {d.alternatives.join('; ')}.</span></p>
      <div className={compact ? '' : 'cols2'}>
        <div><h4>Supporting evidence</h4><ul className="ev sup">{d.supporting.map((e: any, i: number) => <Ev key={i} e={e} />)}</ul></div>
        <div><h4>Contradicting evidence</h4>{d.contradicting.length ? <ul className="ev con">{d.contradicting.map((e: any, i: number) => <Ev key={i} e={e} />)}</ul> : <p className="small muted">None found.</p>}</div>
      </div>
      {d.missing_evidence.length > 0 && <><h4>Missing evidence / data gaps</h4><ul className="ev miss">{d.missing_evidence.map((m: any, i: number) => <li key={i}>{m.parameter}{m.parameter_id ? ` (${m.parameter_id})` : ''} — {m.status}: {m.why}</li>)}</ul></>}
      <p className="out"><b>Output to maintenance:</b> {d.output_to_maintenance}</p>
      <div className="small">Review: <b>{d.review.status}</b>{d.review.reviewer && ` by ${d.review.reviewer} at ${fmtDateTime(d.review.at)}`}{d.review.comment && ` — “${d.review.comment}”`}{d.review.failure_label && ` · label: ${d.review.failure_label}`}</div>
      {!compact && can(role, 'review') && (
        <div className="review">
          <input placeholder="Review comment" value={comment} onChange={e => setComment(e.target.value)} aria-label="Review comment" />
          <input placeholder="Failure label (if confirmed)" value={label} onChange={e => setLabel(e.target.value)} aria-label="Failure label" />
          <button onClick={() => review('confirmed')}>Confirm</button>
          <button onClick={() => review('rejected')}>Reject</button>
          <button onClick={() => review('needs more evidence')}>Needs more evidence</button>
          {can(role, 'work') && <button className="pri" onClick={draftWork}>Draft work request</button>}
        </div>)}
      {msg && <p className="small note">{msg}</p>}
    </div>
  )
}

export function Diagnostics({ role, tick, onAsset }: { role?: Role; tick: number; onAsset: (id: string) => void }) {
  const [list, setList] = useState<any[] | null>(null)
  const [n, setN] = useState(0)
  useEffect(() => { api('/api/diagnostics').then(setList) }, [Math.floor(tick / 3), n])
  return (
    <div className="page">
      <h1>Diagnostic workspace</h1>
      <p className="lede">Rule-based hypotheses (stage A: approved limits, trends, normalisation). Every result stays <b>suspected</b> until a qualified engineer records a review. No automatic field action.</p>
      <LimitsOverview role={role} tick={Math.floor(tick / 3)} onAsset={onAsset} />
      <h2>Diagnostic hypotheses</h2>
      {list === null ? <p className="muted">Loading…</p> : list.length === 0 ? <Empty>No active hypotheses. Start a scenario in Admin → Simulation to see one.</Empty> :
        list.map(d => <DiagnosticCard key={d.key} d={d} role={role} onAsset={onAsset} onChanged={() => setN(n + 1)} />)}
    </div>
  )
}
