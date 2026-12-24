import { useEffect, useState } from 'react'
import { api, fmtAge, fmtDateTime, fmtUtc, fmtVal, type Role } from './api'
import { Chart, Empty, Quality, SevBadge, SimBadge, StatusBadge } from './ui'
import { DiagnosticCard } from './pages/Diagnostics'
import { LimitsEditor } from './Limits'

const POS_LABEL: Record<string, string> = { open: 'Open', closed: 'Closed', intermediate: 'Intermediate', unknown: 'Unknown' }

export function AssetDrawer({ id, role, tick, onClose, onShow3D, onAsk }: {
  id: string; role?: Role; tick: number; onClose: () => void; onShow3D: (id: string) => void; onAsk: (id: string) => void
}) {
  const [a, setA] = useState<any>(null)
  const [err, setErr] = useState('')
  const [tab, setTab] = useState('live')
  const [trend, setTrend] = useState<{ p: string; c: string } | null>(null)
  const [hist, setHist] = useState<any>(null)

  useEffect(() => { setA(null); setTab('live'); setTrend(null); setErr('') }, [id])
  useEffect(() => {
    api(`/api/assets/${encodeURIComponent(id)}`).then(setA).catch(e => setErr(e.message))
  }, [id, tick])
  useEffect(() => {
    if (!trend) return
    api(`/api/assets/${encodeURIComponent(id)}/history?parameter_id=${trend.p}&minutes=30&component=${trend.c}`).then(setHist)
  }, [trend, tick, id])

  if (err) return <aside className="drawer"><button className="x" onClick={onClose} aria-label="Close">×</button><p className="err">{err}</p></aside>
  if (!a) return <aside className="drawer"><p className="muted">Loading {id}…</p></aside>
  const numeric = a.params.filter((p: any) => p.configured && p.latest && typeof p.latest.value === 'number')
  const openAlerts = a.alerts.filter((x: any) => x.state !== 'closed')
  return (
    <aside className="drawer" aria-label={`Asset ${a.name}`}>
      <button className="x" onClick={onClose} aria-label="Close asset panel">×</button>
      <div className="dh">
        <div className="muted small">{a.asset_id} · {a.class_name} · {a.bay_name}</div>
        <h2>{a.name}</h2>
        <div className="row wrap">
          <StatusBadge s={a.status.status} />
          {a.status.position && <span className="pos">Position: <b>{POS_LABEL[a.status.position] || a.status.position}</b></span>}
          <SimBadge />
        </div>
        <div className="row wrap small" style={{ marginTop: 8 }}>
          <span>Health: <b>{a.status.health.index ?? '–'}</b> <span className="muted">({a.status.health.label})</span></span>
          <span>Data coverage: <b>{a.status.coverage ?? '–'}{a.status.coverage !== null && '%'}</b></span>
        </div>
        <div className="row" style={{ marginTop: 10 }}>
          {a.model_node && <button onClick={() => onShow3D(a.asset_id)}>Show in 3D</button>}
          <button onClick={() => onAsk(a.asset_id)}>Ask copilot</button>
        </div>
      </div>
      <div className="tabs small" role="tablist">
        {[['live', 'Live values'], ['trend', 'Trends'], ['alarms', `Alarms (${openAlerts.length})`], ['diag', `Diagnostics (${a.diagnostics.length})`], ['docs', 'Documents'], ['info', 'Nameplate'], ['work', `Work (${a.work.length})`]]
          .map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}
      </div>
      <div className="dbody">
        {tab === 'live' && (
          <table className="tbl">
            <thead><tr><th>Parameter</th><th className="n">Value</th><th>Quality</th><th>Last seen</th></tr></thead>
            <tbody>
              {a.params.map((p: any) => {
                const l = p.latest
                return (
                  <tr key={p.parameter_id + p.component} className={!p.configured ? 'dim' : ''}>
                    <td><span className="pid">{p.parameter_id}</span> {p.name} <span className={`pri ${p.priority}`}>{p.priority}</span></td>
                    <td className="n">{!p.configured ? <span className="muted">not configured</span> : l ? (l.quality === 'STALE' ? <span className="muted" title={`Last value ${fmtVal(l.value, l.unit)}`}>unknown</span> : fmtVal(l.value, l.unit)) : <span className="muted">no data</span>}</td>
                    <td>{p.configured && (l ? <Quality q={l.quality} age={l.age_s} /> : <Quality q="STALE" />)}</td>
                    <td className="small muted" title={l ? `observed ${fmtUtc(l.observed_at)}, received ${fmtUtc(l.received_at)}; ${l.source}` : ''}>{l ? fmtAge(l.age_s) : ''}</td>
                  </tr>)
              })}
            </tbody>
          </table>)}
        {tab === 'trend' && (
          <div>
            {numeric.length === 0 ? <Empty>No configured numeric parameters on this asset.</Empty> : <>
              <label className="small">Parameter{' '}
                <select value={trend ? trend.p + '|' + trend.c : ''} onChange={e => { const [p, c] = e.target.value.split('|'); setTrend({ p, c }) }}>
                  <option value="">Choose…</option>
                  {numeric.map((p: any) => <option key={p.parameter_id + p.component} value={p.parameter_id + '|' + p.component}>{p.parameter_id} {p.name}</option>)}
                </select></label>
              {trend && hist && <>
                <Chart series={[{ label: `${hist.parameter_id}${hist.component ? ' ' + hist.component : ''}`, color: '#5aa9e6', unit: hist.unit, points: hist.samples.map((s: any) => ({ t: s.t, v: s.q === 'GOOD' || s.q === 'UNCERTAIN' ? s.v : null })) }]}
                  events={hist.events.map((e: any) => ({ t: e.raised_at, label: e.title }))} yLabel={hist.unit} />
                {hist.stats && <p className="small muted">Last 30 min · min {fmtVal(hist.stats.min, hist.unit)} · max {fmtVal(hist.stats.max, hist.unit)} · mean {fmtVal(hist.stats.mean, hist.unit)} · {hist.samples.length} samples. Gaps over {hist.gap_s} s are left blank.</p>}
              </>}
            </>}
          </div>)}
        {tab === 'alarms' && (a.alerts.length === 0 ? <Empty>No alarms recorded for this asset.</Empty> :
          <ul className="list">{a.alerts.map((x: any) => (
            <li key={x.alert_id}><SevBadge s={x.severity} /> <b>{x.title}</b><div className="small muted">#{x.alert_id} · {x.state}{x.active ? ' · active' : ' · condition cleared'}{x.stale ? ' · data stale' : ''} · raised {fmtDateTime(x.raised_at)}</div></li>))}</ul>)}
        {tab === 'diag' && <>
          <LimitsEditor asset={a} role={role} onSaved={() => api(`/api/assets/${encodeURIComponent(id)}`).then(setA)} />
          {a.diagnostics.length === 0 ? <Empty>No diagnostic hypotheses are active for this asset.</Empty> :
            a.diagnostics.map((d: any) => <DiagnosticCard key={d.key} d={d} role={role} compact />)}
        </>}
        {tab === 'docs' && (a.documents.length === 0 ? <Empty>No approved applicable document is connected for this equipment class.</Empty> :
          <ul className="list">{a.documents.map((d: any) => (
            <li key={d.doc_id + d.revision}><b>{d.doc_id} rev {d.revision}</b> — {d.title}
              <div className="small muted">{d.approval_state}{d.is_current ? ' · current' : ' · not current (excluded from copilot)'} · effective {d.effective_date}{!d.accessible && ' · not permitted for your role'}</div></li>))}</ul>)}
        {tab === 'info' && (
          <div className="small">
            <p className="muted">Generic model — not as-built. {a.ratings_note}</p>
            <table className="tbl"><tbody>
              {[['Asset id (immutable)', a.asset_id], ['3D model node', a.model_node || '–'], ['Class', a.class_name], ['Bay', a.bay_name], ['Voltage level', a.voltage_level], ['Serial / model', a.serial_model], ['Commissioning date', a.commissioning_date || 'not provided'],
                ...Object.entries(a.ratings || {}).map(([k, v]) => [k.replace(/_/g, ' '), String(v)])].map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>)}
            </tbody></table>
            {a.function && <p>{a.function}</p>}
          </div>)}
        {tab === 'work' && (a.work.length === 0 ? <Empty>No work requests for this asset.</Empty> :
          <ul className="list">{a.work.map((w: any) => <li key={w.work_id}><b>#{w.work_id} {w.title}</b><div className="small muted">{w.state} · by {w.created_by} · {fmtDateTime(w.created_at)}</div></li>)}</ul>)}
      </div>
    </aside>
  )
}
