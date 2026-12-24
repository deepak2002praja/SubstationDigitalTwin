import { useEffect, useState } from 'react'
import { api, fmtTime, fmtVal, type Tick } from '../api'
import { STATUS, StatusBadge } from '../ui'

export function Overview({ tick, live, onAsset, go }: { tick: number; live: Tick | null; onAsset: (id: string) => void; go: (p: string) => void }) {
  const [o, setO] = useState<any>(null)
  useEffect(() => { api('/api/overview').then(setO) }, [tick])
  if (!o) return <div className="page"><p className="muted">Loading…</p></div>
  const k = live?.kpis || o.kpis
  const q = k.quality || {}
  const tile = (label: string, v: any, unit: string, d: number, qk?: string) => (
    <div className="kpi" key={label}>
      <span>{label}</span>
      <b>{v === null || v === undefined ? '–' : fmtVal(v, '', d)}</b><i>{unit}</i>
      {qk && q[qk] && q[qk] !== 'GOOD' && <em className="q q-stale">{q[qk]}</em>}
    </div>)
  const order = ['critical', 'abnormal', 'warning', 'maintenance', 'stale', 'normal', 'unconfigured']
  const health = [...o.health].sort((a: any, b: any) => (a.index ?? -1) - (b.index ?? -1))
  return (
    <div className="page">
      <h1>Site overview</h1>
      <p className="lede">Reference 220/132 kV switchyard · last update {fmtTime(live?.ts || o.last_update)}. Telemetry is simulated; values support decisions and do not replace SCADA annunciation.</p>
      <div className="kpis">
        {tile('Power in (220 kV)', k.power_in_mw, 'MW', 1, 'power_in_mw')}
        {tile('T1 loading', k.t1_loading_pct, '%', 0)}
        {tile('T2 loading', k.t2_loading_pct, '%', 0)}
        {tile('132 kV bus', k.bus132_kv, 'kV', 1)}
        {tile('Frequency', k.frequency_hz, 'Hz', 3, 'frequency_hz')}
        {tile('T1 top oil', k.t1_oil_c, '°C', 1, 't1_oil_c')}
        {tile('DC supply', k.dc_v, 'V', 1, 'dc_v')}
        {tile('Ambient', k.ambient_c, '°C', 1, 'ambient_c')}
      </div>
      <div className="grid2">
        <section className="card">
          <h2>Asset status</h2>
          <div className="counts">
            {order.filter(s => o.status_counts[s]).map(s => (
              <button key={s} className="count" onClick={() => go('yard')}><StatusBadge s={s} /><b>{o.status_counts[s]}</b></button>))}
          </div>
          <p className="small muted">Status is separate from switch position: an open breaker is not automatically a fault, a closed one is not automatically normal. “Data unavailable” never shows as green.</p>
        </section>
        <section className="card">
          <h2>Alarms</h2>
          <div className="counts">
            <button className="count" onClick={() => go('alarms')}><StatusBadge s="critical" /><b>{o.alerts.by_severity.critical}</b></button>
            <button className="count" onClick={() => go('alarms')}><StatusBadge s="abnormal" /><b>{o.alerts.by_severity.abnormal}</b></button>
            <button className="count" onClick={() => go('alarms')}><StatusBadge s="warning" /><b>{o.alerts.by_severity.warning}</b></button>
          </div>
          <p className="small">{o.alerts.active} active · {o.alerts.open} open · <b>{o.alerts.unacknowledged}</b> not acknowledged</p>
          <p className="small muted">Acknowledging here does not acknowledge or reset any protection system.</p>
        </section>
      </div>
      <section className="card">
        <h2>Asset health and data coverage</h2>
        <p className="small muted">Health is an explainable index from active alarms; coverage is the share of configured tags with fresh data. Missing critical (P1) data gives “insufficient data”, never a healthy score. Decision support, not certification.</p>
        <table className="tbl">
          <thead><tr><th>Asset</th><th>Status</th><th className="n">Health</th><th></th><th className="n">Coverage</th></tr></thead>
          <tbody>{health.map((h: any) => (
            <tr key={h.asset_id} className="click" onClick={() => onAsset(h.asset_id)}>
              <td><span className="pid">{h.asset_id}</span> {h.name}</td>
              <td><StatusBadge s={h.status} /></td>
              <td className="n">{h.index ?? '–'}</td><td className="small muted">{h.label}</td>
              <td className="n">{h.coverage ?? '–'}%</td>
            </tr>))}</tbody>
        </table>
      </section>
      <p className="small muted">Legend: {Object.entries(STATUS).map(([k, v]) => `${v.icon} ${v.label}`).join(' · ')}</p>
    </div>
  )
}
