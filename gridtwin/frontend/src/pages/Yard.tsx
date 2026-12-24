import { useEffect, useMemo, useState, type RefObject } from 'react'
import { api, type AssetRow, type Tick } from '../api'
import { STATUS, StatusBadge } from '../ui'

export function postTwin(frame: RefObject<HTMLIFrameElement | null>, msg: unknown) {
  frame.current?.contentWindow?.postMessage(msg, window.location.origin)
}

export function Yard({ frame, live, selected, onAsset, tick }: {
  frame: RefObject<HTMLIFrameElement | null>; live: Tick | null; selected: string | null; onAsset: (id: string) => void; tick: number
}) {
  const [assets, setAssets] = useState<AssetRow[]>([])
  const [q, setQ] = useState('')
  const [bay, setBay] = useState('')
  const [cls, setCls] = useState('')
  const [st, setSt] = useState('')
  useEffect(() => { api<AssetRow[]>('/api/assets').then(setAssets) }, [Math.floor(tick / 5)])
  const status = (a: AssetRow) => live?.status[a.asset_id] || a.status
  const bays = useMemo(() => [...new Map(assets.map(a => [a.bay_id, a.bay_name])).entries()], [assets])
  const classes = useMemo(() => [...new Map(assets.map(a => [a.class, a.class_name])).entries()], [assets])
  const shown = assets.filter(a => (!bay || a.bay_id === bay) && (!cls || a.class === cls) && (!st || status(a) === st) &&
    (!q || a.asset_id.toLowerCase().includes(q.toLowerCase()) || a.name.toLowerCase().includes(q.toLowerCase())))
  const filtered = !!(bay || cls || st || q)
  useEffect(() => { postTwin(frame, { type: 'gt-filter', ids: filtered ? shown.filter(a => a.model_node).map(a => a.asset_id) : null }) }, [bay, cls, st, q, assets.length])
  const go = (id: string) => { onAsset(id); postTwin(frame, { type: 'gt-select', id }) }
  return (
    <div className="yard">
      <div className="yside">
        <input type="search" placeholder="Search asset id or name" value={q} onChange={e => setQ(e.target.value)} aria-label="Search asset id or name"
          onKeyDown={e => { if (e.key === 'Enter' && shown[0]) go(shown[0].asset_id) }} />
        <div className="row wrap">
          <select value={bay} onChange={e => setBay(e.target.value)} aria-label="Bay filter"><option value="">All bays</option>{bays.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
          <select value={cls} onChange={e => setCls(e.target.value)} aria-label="Equipment filter"><option value="">All equipment</option>{classes.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
          <select value={st} onChange={e => setSt(e.target.value)} aria-label="Status filter"><option value="">Any status</option>{Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select>
        </div>
        <div className="small muted">{shown.length} of {assets.length} assets{filtered && ' · other labels hidden in 3D'}</div>
        <ul className="alist">
          {shown.map(a => (
            <li key={a.asset_id} className={selected === a.asset_id ? 'cur' : ''}>
              <button onClick={() => go(a.asset_id)}>
                <span className="pid">{a.asset_id}</span><span className="nm">{a.name}</span><StatusBadge s={status(a)} />
              </button>
            </li>))}
        </ul>
      </div>
    </div>
  )
}
