import { useEffect, useRef, useState } from 'react'
import { api, setToken, type User } from './api'

const ROLE_LABEL: Record<string, string> = { admin: 'Administrator', engineer: 'Maintenance engineer', approver: 'Approver', operator: 'Operator', viewer: 'Viewer', auditor: 'Auditor' }

/** Hotspots on the background photo (percent of the picture). */
const SPOTS: { id: string; x: number; y: number; n: string; t: string; d: string; w: string[] }[] = [
  { id: 'tx', x: 63.4, y: 63.8, n: 'Transformer', t: 'Power transformer', d: 'Steps the voltage between the yard levels. Radiators and fans carry away the heat.', w: ['Oil and winding temperature', 'Dissolved gas', 'Load'] },
  { id: 'gantry', x: 63.4, y: 15, n: 'Gantry', t: 'Line gantry', d: 'Strain insulators take the conductors from the line into the bays.', w: ['Bus voltage', 'Hot joints', 'Conductor clearance'] },
  { id: 'cb', x: 28, y: 50, n: 'Breakers', t: 'Disconnectors and breakers', d: 'Breakers interrupt load and fault current; disconnectors isolate a section for safe work.', w: ['Open / closed position', 'SF₆ gas pressure', 'Operation count'] },
  { id: 'ct', x: 41.7, y: 55, n: 'CT / VT', t: 'Current and voltage transformers', d: 'Scale high voltage and current down for protection and metering.', w: ['Secondary readings', 'Insulation health', 'Data quality'] },
  { id: 'room', x: 88.5, y: 58, n: 'Control room', t: 'Control building', d: 'Houses the protection relays, control panels and station batteries.', w: ['Protection alarms', 'DC supply voltage', 'Communication status'] },
  { id: 'gate', x: 87.6, y: 83, n: 'Gate', t: 'Gate and fence', d: 'The earthed perimeter fence and gate keep the live yard secure.', w: ['Earthing continuity', 'Access', 'Fence condition'] },
]
const ZOOM = 1.7

/** Scale about the spot, then slide it toward the clear left side without showing the picture's edges. */
function zoomStyle(i: number | null) {
  if (i === null) return { transform: 'none', transformOrigin: '50% 50%' }
  const { x, y } = SPOTS[i]
  const clamp = (v: number, c: number) => Math.min(c * (ZOOM - 1), Math.max((100 - c) * (1 - ZOOM), v))
  return { transform: `translate(${clamp(36 - x, x)}%, ${clamp(50 - y, y)}%) scale(${ZOOM})`, transformOrigin: `${x}% ${y}%` }
}

type Spark = { id: number; x: number; y: number; arcs: string[] }
function makeSpark(id: number, x: number, y: number): Spark {
  const arcs = Array.from({ length: 7 }, (_, k) => {
    let a = (k / 7) * Math.PI * 2 + Math.random(), cx = 0, cy = 0, d = 'M0,0'
    for (let j = 0; j < 5; j++) { a += (Math.random() - 0.5) * 1.3; const r = 9 + Math.random() * 13; cx += Math.cos(a) * r; cy += Math.sin(a) * r; d += ` L${cx.toFixed(1)},${cy.toFixed(1)}` }
    return d
  })
  return { id, x, y, arcs }
}

function PhotoBg({ px, py }: { px: number; py: number }) {
  const [hover, setHover] = useState<string | null>(null)
  const [sel, setSel] = useState<number | null>(null)
  const [tour, setTour] = useState(false)
  const [sparks, setSparks] = useState<Spark[]>([])
  const next = useRef(0)
  const go = (i: number | null) => { setTour(false); setSel(i) }
  const step = (i: number, by: number) => (i + by + SPOTS.length) % SPOTS.length
  useEffect(() => {
    if (!tour) return
    const t = setInterval(() => setSel(i => ((i ?? -1) + 1) % SPOTS.length), 4500)
    return () => clearInterval(t)
  }, [tour])
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') go(null)
      else if (e.key === 'ArrowRight') { setTour(false); setSel(i => i === null ? 0 : step(i, 1)) }
      else if (e.key === 'ArrowLeft') { setTour(false); setSel(i => i === null ? SPOTS.length - 1 : step(i, -1)) }
    }
    addEventListener('keydown', key); return () => removeEventListener('keydown', key)
  }, [])
  const zap = (e: React.MouseEvent) => {
    if (sel !== null) return go(null)
    const sp = makeSpark(next.current++, e.clientX, e.clientY)
    setSparks(l => [...l, sp]); setTimeout(() => setSparks(l => l.filter(v => v.id !== sp.id)), 600)
  }
  const cur = sel === null ? null : SPOTS[sel]
  return (
    <>
      <div className="lp-photo" onClick={zap}>
        <div className="lp-pan" style={{ transform: `translate(${px * 14}px, ${py * 8}px)` }}>
          <div className="lp-img">
            <div className="lp-zoom" style={zoomStyle(sel)}>
              <img src="/landing-bg.jpg" alt="" />
              {SPOTS.map((s, i) => (
                <button key={s.id} aria-label={s.t} className={`lp-spot${hover === s.id || sel === i ? ' on' : ''}`}
                  style={{ left: s.x + '%', top: s.y + '%', transform: `scale(${sel === null ? 1 : 1 / ZOOM})` }}
                  onClick={e => { e.stopPropagation(); go(sel === i ? null : i) }}
                  onPointerEnter={() => setHover(s.id)} onPointerLeave={() => setHover(null)}>
                  <i />
                  {hover === s.id && sel === null && <span className={`lp-pop${s.x > 60 ? ' left' : ''}${s.y < 30 ? ' below' : ''}`}><b>{s.t}</b>Click to zoom in</span>}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
      <div className="lp-shade" />
      <div className="lp-torch" />
      {sparks.map(s => (
        <svg key={s.id} className="lp-spark" style={{ left: s.x, top: s.y }} aria-hidden>{s.arcs.map((d, k) => <path key={k} d={d} />)}<circle r="6" /></svg>
      ))}
      {cur && sel !== null && (
        <div className="lp-card" key={cur.id} role="dialog" aria-label={cur.t}>
          <button className="lp-x" onClick={() => go(null)} aria-label="Close">×</button>
          <small>{sel + 1} of {SPOTS.length}</small>
          <h3>{cur.t}</h3>
          <p>{cur.d}</p>
          <ul>{cur.w.map(w => <li key={w}>{w}</li>)}</ul>
          <div className="lp-nav"><button onClick={() => go(step(sel, -1))}>← Previous</button><button onClick={() => go(step(sel, 1))}>Next →</button></div>
          {tour && <div className="lp-progress" />}
        </div>
      )}
      <nav className="lp-dock" aria-label="Explore the yard">
        <button className={`lp-tour${tour ? ' on' : ''}`} onClick={() => { if (tour) return go(null); setSel(0); setTour(true) }}>{tour ? '■ Stop tour' : '▶ Take a tour'}</button>
        {SPOTS.map((s, i) => (
          <button key={s.id} className={sel === i ? 'on' : ''} onClick={() => go(sel === i ? null : i)}
            onPointerEnter={() => setHover(s.id)} onPointerLeave={() => setHover(null)}>{s.n}</button>
        ))}
      </nav>
    </>
  )
}

export function Landing({ onDone }: { onDone: (u: User) => void }) {
  const [users, setUsers] = useState<User[]>([])
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState('')
  const [p, setP] = useState({ x: 0, y: 0 })
  const raf = useRef(0)
  useEffect(() => { fetch('/api/users').then(r => r.json()).then(setUsers).catch(() => setErr('The server is not reachable. Start it with run.ps1 and reload.')) }, [])
  useEffect(() => {
    const mv = (e: PointerEvent) => {
      cancelAnimationFrame(raf.current)
      raf.current = requestAnimationFrame(() => {
        const el = document.querySelector<HTMLElement>('.landing')
        el?.style.setProperty('--mx', e.clientX + 'px'); el?.style.setProperty('--my', e.clientY + 'px')
        setP({ x: (e.clientX / innerWidth - 0.5) * -2, y: (e.clientY / innerHeight - 0.5) * -2 })
      })
    }
    addEventListener('pointermove', mv); return () => { removeEventListener('pointermove', mv); cancelAnimationFrame(raf.current) }
  }, [])
  const pick = async (id: string) => {
    setBusy(id); setErr('')
    try { const r = await api('/api/login', { body: { user_id: id } }); setToken(r.token); onDone(r) } catch (e: any) { setErr(e.message); setBusy('') }
  }
  return (
    <div className="landing">
      <PhotoBg px={p.x} py={p.y} />
      <div className="lp-panel">
        <div className="lp-brand"><span className="lp-logo" aria-hidden>⚡</span><div><b>SIXDX</b><span>GridTwin AI</span></div></div>
        <h1>Switchyard digital twin</h1>
        <p className="lp-lede">Live 3D yard, alarms, diagnostics and an AI maintenance copilot for your 220/132 kV substation.</p>
        <div className="lp-chips"><span>220 kV</span><span>132 kV</span><span>33 kV</span><span>11 kV</span><span className="lp-simchip">SIMULATED DATA</span></div>
        <h2>Sign in</h2>
        <div className="lp-users">
          {users.map(u => (
            <button key={u.user_id} onClick={() => pick(u.user_id)} disabled={!!busy}>
              <span className="lp-av" aria-hidden>{u.name.slice(0, 2).toUpperCase()}</span>
              <span className="lp-who"><b>{u.name}</b><small>{ROLE_LABEL[u.role] || u.role}</small></span>
              <span className="lp-go" aria-hidden>{busy === u.user_id ? '…' : '→'}</span>
            </button>
          ))}
        </div>
        {err && <p className="err small">{err}</p>}
        <p className="lp-foot">Administrators add users in Admin → Users. Click the dots to explore, or click the yard for a spark.</p>
      </div>
    </div>
  )
}
