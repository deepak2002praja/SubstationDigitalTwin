import { useMemo, useState } from 'react'
import { fmtTime } from './api'

export const STATUS: Record<string, { label: string; icon: string; cls: string }> = {
  normal: { label: 'Normal', icon: '●', cls: 's-normal' },
  warning: { label: 'Warning', icon: '▲', cls: 's-warning' },
  abnormal: { label: 'Attention', icon: '◆', cls: 's-abnormal' },
  critical: { label: 'Critical', icon: '✖', cls: 's-critical' },
  maintenance: { label: 'Maintenance', icon: '⚒', cls: 's-maint' },
  stale: { label: 'Data unavailable', icon: '?', cls: 's-stale' },
  unconfigured: { label: 'Not monitored', icon: '○', cls: 's-unconf' },
}
export const STATUS_COLOR: Record<string, string> = {
  normal: '#3fb768', warning: '#e8c547', abnormal: '#f08a3c', critical: '#ef4b4b', maintenance: '#4d8fe8', stale: '#8a949c', unconfigured: '#4a535a',
}

export function StatusBadge({ s }: { s: string }) {
  const m = STATUS[s] || { label: s, icon: '·', cls: 's-unconf' }
  return <span className={`badge ${m.cls}`}><i aria-hidden>{m.icon}</i>{m.label}</span>
}

export function SevBadge({ s }: { s: string }) {
  const map: Record<string, string> = { critical: 'critical', abnormal: 'abnormal', warning: 'warning' }
  return <StatusBadge s={map[s] || s} />
}

export function Quality({ q, age }: { q: string; age?: number }) {
  const cls = q === 'GOOD' ? 'q-good' : q === 'UNCERTAIN' ? 'q-unc' : q === 'STALE' ? 'q-stale' : 'q-bad'
  return <span className={`q ${cls}`} title={age !== undefined ? `${Math.round(age)} s since source time` : undefined}>{q}</span>
}

export function SimBadge() {
  return <span className="sim" title="All telemetry, thresholds and diagnostics in this deployment are simulated">SIMULATED</span>
}

export interface Series { label: string; color: string; points: { t: number; v: number | null }[]; unit?: string }

/** Multi-series line chart with explicit gaps (no interpolation across missing readings) and event markers. */
export function Chart({ series, height = 220, gapS = 60, events = [], yLabel, t0: T0, t1: T1 }: {
  series: Series[]; height?: number; gapS?: number; events?: { t: number; label: string; color?: string }[]; yLabel?: string; t0?: number; t1?: number
}) {
  const [hover, setHover] = useState<number | null>(null)
  const W = 760, H = height, L = 52, R = 12, T = 12, B = 26
  const all = series.flatMap(s => s.points.filter(p => p.v !== null)) as { t: number; v: number }[]
  const dom = useMemo(() => {
    if (!all.length) return null
    let t0 = Math.min(...all.map(p => p.t)), t1 = Math.max(...all.map(p => p.t))
    for (const e of events) { t0 = Math.min(t0, e.t); t1 = Math.max(t1, e.t) }
    if (T0 !== undefined) t0 = T0
    if (T1 !== undefined) t1 = T1
    let v0 = Math.min(...all.map(p => p.v)), v1 = Math.max(...all.map(p => p.v))
    if (v1 - v0 < 1e-6) { v0 -= 1; v1 += 1 }
    const pad = (v1 - v0) * 0.08
    return { t0, t1: Math.max(t1, t0 + 1), v0: v0 - pad, v1: v1 + pad }
  }, [series, events, T0, T1])
  if (!dom) return <div className="empty">No samples in this window. Missing data is shown as missing, not as zero.</div>
  const x = (t: number) => L + (t - dom.t0) / (dom.t1 - dom.t0) * (W - L - R)
  const y = (v: number) => T + (1 - (v - dom.v0) / (dom.v1 - dom.v0)) * (H - T - B)
  const path = (pts: Series['points']) => {
    let d = '', prev: number | null = null
    for (const p of pts) {
      if (p.v === null) { prev = null; continue }
      const gap = prev === null || p.t - prev > gapS
      d += `${gap ? 'M' : 'L'}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`
      prev = p.t
    }
    return d
  }
  const ticks = 5
  const hv = hover !== null ? series.map(s => {
    let best: { t: number; v: number | null } | null = null
    for (const p of s.points) if (!best || Math.abs(p.t - hover) < Math.abs(best.t - hover)) best = p
    return { s, p: best }
  }) : []
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Trend chart: ${series.map(s => s.label).join(', ')}`}
        onMouseMove={e => { const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect(); const px = (e.clientX - r.left) / r.width * W; if (px >= L) setHover(dom.t0 + (px - L) / (W - L - R) * (dom.t1 - dom.t0)) }}
        onMouseLeave={() => setHover(null)}>
        {Array.from({ length: ticks + 1 }, (_, i) => dom.v0 + (dom.v1 - dom.v0) * i / ticks).map((v, i) => (
          <g key={i}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="grid" /><text x={L - 6} y={y(v) + 4} textAnchor="end" className="axis">{Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(Math.abs(v) >= 10 ? 1 : 2)}</text></g>
        ))}
        {Array.from({ length: 5 }, (_, i) => dom.t0 + (dom.t1 - dom.t0) * i / 4).map((t, i) => (
          <text key={i} x={x(t)} y={H - 6} textAnchor={i === 0 ? 'start' : i === 4 ? 'end' : 'middle'} className="axis">{fmtTime(t)}</text>
        ))}
        {yLabel && <text x={4} y={T + 2} className="axis" dominantBaseline="hanging">{yLabel}</text>}
        {events.filter(e => e.t >= dom.t0 && e.t <= dom.t1).map((e, i) => (
          <g key={i}><line x1={x(e.t)} x2={x(e.t)} y1={T} y2={H - B} stroke={e.color || '#ef4b4b'} strokeDasharray="3 3" /><title>{e.label}</title></g>
        ))}
        {series.map((s, i) => <path key={i} d={path(s.points)} fill="none" stroke={s.color} strokeWidth={2} />)}
        {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} stroke="#8a949c" strokeWidth={1} />}
      </svg>
      {hover !== null && <div className="tip">{fmtTime(hover)} · {hv.map(({ s, p }, i) => <span key={i} style={{ color: s.color }}>{s.label}: {p && p.v !== null ? `${p.v.toFixed(2)} ${s.unit || ''}` : 'no data'} </span>)}</div>}
      <div className="legend">{series.map((s, i) => <span key={i}><i style={{ background: s.color }} />{s.label}</span>)}</div>
    </div>
  )
}

export function Empty({ children }: { children: React.ReactNode }) { return <div className="empty">{children}</div> }
