import { useEffect, useState } from 'react'
import { api, can, fmtVal, getToken, type Role } from '../api'
import { Chart, Empty } from '../ui'

const COLORS = ['#5aa9e6', '#f0a35e', '#7bd389', '#d98ad9', '#e8c547', '#ef6f6c']
const PRESETS: Record<string, [string, string, string][]> = {
  'T1 thermal': [['T1', 'P021', ''], ['T1', 'P022', ''], ['WS-01', 'P066', ''], ['T1', 'P036', '']],
  'L1 breaker SF6': [['L1-CB', 'P019', ''], ['A-CB', 'P019', ''], ['L1-CB', 'P046', '']],
  'Line power': [['L1-CT', 'P031', ''], ['L2-CT', 'P031', ''], ['F1-CT', 'P031', '']],
  'DC supply': [['DCDB', 'P026', '']],
  'Isolator contacts': [['A-89S', 'P049', ''], ['B-89S', 'P049', ''], ['WS-01', 'P066', '']],
}

export function Trends({ role, tick, assets }: { role?: Role; tick: number; assets: any[] }) {
  const [sel, setSel] = useState<[string, string, string][]>(PRESETS['T1 thermal'])
  const [minutes, setMinutes] = useState(30)
  const [data, setData] = useState<any[]>([])
  const [add, setAdd] = useState({ a: '', p: '' })
  const [params, setParams] = useState<any[]>([])
  useEffect(() => {
    Promise.all(sel.map(([a, p, c]) => api(`/api/assets/${a}/history?parameter_id=${p}&minutes=${minutes}&component=${c}`).catch(() => null))).then(setData)
  }, [sel, minutes, Math.floor(tick / 2)])
  useEffect(() => { if (add.a) api(`/api/assets/${add.a}`).then(r => setParams(r.params.filter((p: any) => p.configured && p.latest && typeof p.latest.value === 'number'))) }, [add.a])
  const now = Date.now() / 1000
  const groups = new Map<string, any[]>()
  data.forEach((d, i) => { if (d) { const u = d.unit || '(state)'; groups.set(u, [...(groups.get(u) || []), { d, i }]) } })
  const download = async (a: string, p: string) => {
    const r = await fetch(`/api/export/history.csv?asset_id=${a}&parameter_id=${p}&minutes=${minutes}`, { headers: { Authorization: `Bearer ${getToken()}` } })
    const b = await r.blob(); const u = URL.createObjectURL(b); const l = document.createElement('a'); l.href = u; l.download = `${a}_${p}.csv`; l.click(); URL.revokeObjectURL(u)
  }
  return (
    <div className="page">
      <h1>Trends and analytics</h1>
      <p className="lede">Aligned UTC time stamps, one chart per unit, missing readings shown as gaps. Alarm raise times are marked with dashed lines.</p>
      <div className="row wrap filters">
        <span className="small">Presets:</span>{Object.keys(PRESETS).map(k => <button key={k} onClick={() => setSel(PRESETS[k])}>{k}</button>)}
        <span className="spacer" />
        <label className="small">Window <select value={minutes} onChange={e => setMinutes(+e.target.value)}>{[15, 30, 60, 180, 360].map(m => <option key={m} value={m}>{m < 60 ? `${m} min` : `${m / 60} h`}</option>)}</select></label>
      </div>
      <div className="row wrap filters">
        <select value={add.a} onChange={e => setAdd({ a: e.target.value, p: '' })} aria-label="Asset"><option value="">Add series: asset…</option>{assets.filter(a => a.status !== 'unconfigured').map(a => <option key={a.asset_id} value={a.asset_id}>{a.asset_id} {a.name}</option>)}</select>
        <select value={add.p} onChange={e => setAdd({ ...add, p: e.target.value })} aria-label="Parameter" disabled={!add.a}><option value="">parameter…</option>{params.map(p => <option key={p.parameter_id + p.component} value={p.parameter_id + '|' + p.component}>{p.parameter_id} {p.name}</option>)}</select>
        <button disabled={!add.p || sel.length >= 6} onClick={() => { const [p, c] = add.p.split('|'); setSel([...sel, [add.a, p, c]]); setAdd({ a: '', p: '' }) }}>Add</button>
      </div>
      {groups.size === 0 ? <Empty>No data yet for the selected series.</Empty> : [...groups.entries()].map(([unit, items]) => (
        <section className="card" key={unit}>
          <Chart yLabel={unit} t0={now - minutes * 60} t1={now} series={items.map(({ d, i }) => ({
            label: `${sel[i][0]} ${sel[i][1]}${sel[i][2] ? ' ' + sel[i][2] : ''}`, color: COLORS[i % COLORS.length], unit,
            points: d.samples.map((s: any) => ({ t: s.t, v: s.q === 'GOOD' || s.q === 'UNCERTAIN' ? s.v : null })),
          }))} events={items.flatMap(({ d }) => d.events.map((e: any) => ({ t: e.raised_at, label: `${e.title}` })))} />
          <table className="tbl small">
            <thead><tr><th>Series</th><th className="n">Min</th><th className="n">Max</th><th className="n">Mean</th><th className="n">Samples</th><th></th></tr></thead>
            <tbody>{items.map(({ d, i }) => (
              <tr key={i}><td><i className="sw" style={{ background: COLORS[i % COLORS.length] }} />{sel[i].join(' ')}</td>
                <td className="n">{fmtVal(d.stats?.min, unit)}</td><td className="n">{fmtVal(d.stats?.max, unit)}</td><td className="n">{fmtVal(d.stats?.mean, unit)}</td><td className="n">{d.samples.length}</td>
                <td>{can(role, 'export') && <button onClick={() => download(sel[i][0], sel[i][1])}>CSV</button>}<button onClick={() => setSel(sel.filter((_, j) => j !== i))} aria-label="Remove series">Remove</button></td></tr>))}</tbody>
          </table>
        </section>))}
    </div>
  )
}
