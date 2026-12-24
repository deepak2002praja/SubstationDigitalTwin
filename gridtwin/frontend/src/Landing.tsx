import { useEffect, useRef, useState } from 'react'
import { api, setToken, type User } from './api'

const ROLE_LABEL: Record<string, string> = { admin: 'Administrator', engineer: 'Maintenance engineer', approver: 'Approver', operator: 'Operator', viewer: 'Viewer', auditor: 'Auditor' }

/** Hotspots on the background photo (percent of the picture). */
const SPOTS: { id: string; x: number; y: number; t: string; d: string }[] = [
  { id: 'tower', x: 18, y: 30, t: 'Line terminal tower', d: 'Lattice steel structure where the incoming overhead line lands in the yard.' },
  { id: 'gantry', x: 52, y: 24, t: 'Busbar gantry', d: 'Strain insulators carry the conductors across each bay.' },
  { id: 'cb', x: 41, y: 48, t: 'Disconnectors and breakers', d: 'Switching and protection for each bay; positions are tracked in the twin.' },
  { id: 'ct', x: 59, y: 58, t: 'Current and voltage transformers', d: 'Measure current and voltage for protection, metering and the twin.' },
  { id: 'fence', x: 33, y: 86, t: 'Yard fence and gravel', d: 'Earthed perimeter fence and crushed-stone surfacing for step-potential safety.' },
]

function PhotoBg({ px, py }: { px: number; py: number }) {
  const [hot, setHot] = useState<string | null>(null)
  return (
    <div className="lp-photo">
      <div className="lp-pan" style={{ transform: `translate(${px * 14}px, ${py * 8}px)` }}>
        <div className="lp-img">
          <img src="/landing-bg.jpg" alt="" />
          {SPOTS.map(s => (
            <button key={s.id} tabIndex={-1} className={`lp-spot${hot === s.id ? ' on' : ''}`} style={{ left: s.x + '%', top: s.y + '%' }}
              onPointerEnter={() => setHot(s.id)} onPointerLeave={() => setHot(null)}>
              <i />
              {hot === s.id && <span className={`lp-pop${s.x > 60 ? ' left' : ''}${s.y < 30 ? ' below' : ''}`}><b>{s.t}</b>{s.d}</span>}
            </button>
          ))}
        </div>
      </div>
      <div className="lp-shade" />
      <a className="lp-credit" href="https://unsplash.com/photos/a-bunch-of-power-lines-that-are-in-the-dirt-Vu38TclLaNo" target="_blank" rel="noreferrer">Photo: Sam LaRussa / Unsplash</a>
    </div>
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
      raf.current = requestAnimationFrame(() => setP({ x: (e.clientX / innerWidth - 0.5) * -2, y: (e.clientY / innerHeight - 0.5) * -2 }))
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
        <p className="lp-foot">Administrators add users in Admin → Users. Hover the yard to explore the equipment.</p>
      </div>
    </div>
  )
}
