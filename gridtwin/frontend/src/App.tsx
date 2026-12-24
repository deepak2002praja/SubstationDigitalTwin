import { useEffect, useRef, useState } from 'react'
import { api, can, fmtTime, getToken, setToken, type AssetRow, type Tick, type User } from './api'
import { AssetDrawer } from './AssetDrawer'
import { Alarms } from './pages/Alarms'
import { Copilot } from './pages/Copilot'
import { Diagnostics } from './pages/Diagnostics'
import { Admin, Catalogue, Documents, Work } from './pages/Misc'
import { Overview } from './pages/Overview'
import { Trends } from './pages/Trends'
import { postTwin, Yard } from './pages/Yard'
import { SimBadge, STATUS_COLOR } from './ui'

const PAGES: [string, string][] = [['overview', 'Overview'], ['yard', '3D switchyard'], ['alarms', 'Alarms'], ['trends', 'Trends'],
  ['diagnostics', 'Diagnostics'], ['copilot', 'Copilot'], ['work', 'Work'], ['documents', 'Documents'], ['catalogue', 'Catalogue'], ['admin', 'Admin']]

const ROLE_LABEL: Record<string, string> = { admin: 'Administrator', engineer: 'Maintenance engineer', approver: 'Approver', operator: 'Operator', viewer: 'Viewer', auditor: 'Auditor' }

function Login({ onDone }: { onDone: (u: User) => void }) {
  const [users, setUsers] = useState<User[]>([])
  useEffect(() => { fetch('/api/users').then(r => r.json()).then(setUsers) }, [])
  const pick = async (id: string) => { const r = await api('/api/login', { body: { user_id: id } }); setToken(r.token); onDone(r) }
  return (
    <div className="login">
      <h1>SIXDX GridTwin AI</h1>
      <p className="lede">Switchyard digital twin · asset intelligence platform</p>
      <p className="small muted">Choose your account to sign in. Administrators add more users in Admin → Users.</p>
      <div className="users">{users.map(u => <button key={u.user_id} onClick={() => pick(u.user_id)}><b>{u.name}</b><span>{ROLE_LABEL[u.role] || u.role}</span></button>)}</div>
    </div>
  )
}

export default function App() {
  const [me, setMe] = useState<User | null>(() => { const s = sessionStorage.getItem('gt-user'); return s && getToken() ? JSON.parse(s) : null })
  const [page, setPage] = useState(() => location.hash.slice(1) || 'overview')
  const [live, setLive] = useState<Tick | null>(null)
  const [tick, setTick] = useState(0)
  const [conn, setConn] = useState<'connecting' | 'live' | 'lost'>('connecting')
  const [sel, setSel] = useState<string | null>(null)
  const [ctx, setCtx] = useState<string | null>(null)
  const [assets, setAssets] = useState<AssetRow[]>([])
  const [alertVer, setAlertVer] = useState(0)
  const frame = useRef<HTMLIFrameElement>(null)
  const twinReady = useRef(false)

  useEffect(() => { location.hash = page }, [page])
  const shownOnce = useRef(false)
  useEffect(() => { if (page === 'yard' && !shownOnce.current) { shownOnce.current = true; const go = () => postTwin(frame, sel ? { type: 'gt-select', id: sel } : { type: 'gt-view', v: 'overview' }); setTimeout(go, 150); setTimeout(go, 1500) } }, [page])
  useEffect(() => { if (me) sessionStorage.setItem('gt-user', JSON.stringify(me)) }, [me])
  useEffect(() => { if (me) api<AssetRow[]>('/api/assets').then(setAssets).catch(() => { setMe(null) }) }, [me])

  // live channel with reconnect; a lost channel is shown, never hidden
  useEffect(() => {
    if (!me) return
    let ws: WebSocket | null = null, stop = false, timer: number | undefined, watchdog: number | undefined
    const open = () => {
      ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws?token=${encodeURIComponent(getToken())}`)
      ws.onmessage = e => {
        const m: Tick = JSON.parse(e.data)
        setLive(m); setTick(t => t + 1); setConn('live'); setAlertVer(m.alert_version)
        window.clearTimeout(watchdog); watchdog = window.setTimeout(() => setConn('lost'), 8000)
        if (twinReady.current) { postTwin(frame, { type: 'gt-status', status: m.status, colors: STATUS_COLOR }); postTwin(frame, { type: 'gt-sw', breakers: m.breakers }) }
      }
      ws.onclose = ev => { setConn('lost'); if (ev.code === 4401) { setMe(null); return } if (!stop) timer = window.setTimeout(open, 2000) }
    }
    open()
    return () => { stop = true; window.clearTimeout(timer); window.clearTimeout(watchdog); ws?.close() }
  }, [me])

  // messages from the embedded 3D twin
  useEffect(() => {
    const h = (e: MessageEvent) => {
      if (e.origin !== location.origin || !e.data || typeof e.data !== 'object') return
      if (e.data.type === 'gt-ready') { twinReady.current = true; if (live) { postTwin(frame, { type: 'gt-status', status: live.status, colors: STATUS_COLOR }); postTwin(frame, { type: 'gt-sw', breakers: live.breakers }) } }
      if (e.data.type === 'gt-select' && typeof e.data.id === 'string') setSel(e.data.id)
    }
    window.addEventListener('message', h)
    return () => window.removeEventListener('message', h)
  }, [live])

  if (!me) return <Login onDone={u => setMe(u)} />
  const openAsset = (id: string) => setSel(id)
  const show3D = (id: string) => { setPage('yard'); postTwin(frame, { type: 'gt-select', id }) }
  const ask = (id: string) => { setCtx(id); setPage('copilot') }
  const crit = live ? Object.values(live.status).filter(s => s === 'critical').length : 0
  return (
    <div className={`app ${sel ? 'has-drawer' : ''}`}>
      <header className="top">
        <div className="brand"><b>SIXDX GridTwin AI</b><span className="small muted">Reference 220/132 kV switchyard</span></div>
        <SimBadge />
        <span className={`conn ${conn}`} role="status">{conn === 'live' ? `● Live · ${fmtTime(live?.ts)}` : conn === 'lost' ? '● Live data lost — values may be stale' : '● Connecting…'}</span>
        {live && live.active_scenarios.length > 0 && <span className="scen">Scenario: {live.active_scenarios.join(', ')}</span>}
        <span className="spacer" />
        {crit > 0 && <button className="critbtn" onClick={() => setPage('alarms')}>{crit} critical</button>}
        <span className="small">{me.name} <span className="muted">({ROLE_LABEL[me.role] || me.role})</span></span>
        <button onClick={() => { setToken(''); sessionStorage.removeItem('gt-user'); setMe(null) }}>Sign out</button>
      </header>
      <nav className="nav" aria-label="Sections">
        {PAGES.filter(([k]) => k !== 'copilot' || can(me.role, 'copilot') || true).map(([k, l]) => <button key={k} className={page === k ? 'on' : ''} aria-current={page === k} onClick={() => setPage(k)}>{l}</button>)}
      </nav>
      {conn === 'lost' && <div className="banner">The live connection to the platform is lost. Values on screen are frozen and may be stale; reconnecting…</div>}
      <main>
        <div className="yardwrap" style={{ display: page === 'yard' ? '' : 'none' }}>
          <Yard frame={frame} live={live} selected={sel} onAsset={openAsset} tick={tick} />
          <div className="twin">
            <iframe ref={frame} src="/twin/index.html?embed=1" title="3D switchyard twin" onLoad={() => { /* twin posts gt-ready when its scene is built */ }} />
            <div className="twinnote small">Generic model, not as-built. Colours: status from the platform; flow animation is illustrative.</div>
          </div>
        </div>
        {page === 'overview' && <Overview tick={tick} live={live} onAsset={openAsset} go={setPage} />}
        {page === 'alarms' && <Alarms role={me.role} live={alertVer} onAsset={openAsset} />}
        {page === 'trends' && <Trends role={me.role} tick={tick} assets={assets} />}
        {page === 'diagnostics' && <Diagnostics role={me.role} tick={tick} onAsset={openAsset} />}
        {page === 'copilot' && <Copilot role={me.role} assets={assets} context={ctx} setContext={setCtx} />}
        {page === 'work' && <Work role={me.role} tick={tick} onAsset={openAsset} />}
        {page === 'documents' && <Documents role={me.role} />}
        {page === 'catalogue' && <Catalogue />}
        {page === 'admin' && <Admin role={me.role} active={live?.active_scenarios || []} />}
      </main>
      {sel && <AssetDrawer id={sel} role={me.role} tick={Math.floor(tick / 2)} onClose={() => setSel(null)} onShow3D={show3D} onAsk={ask} />}
    </div>
  )
}
