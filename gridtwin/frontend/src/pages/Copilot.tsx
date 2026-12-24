import { Fragment, useEffect, useRef, useState } from 'react'
import { api, can, fmtDateTime, type Role } from '../api'
import { Empty } from '../ui'

function inline(t: string) {
  const parts = t.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
  return parts.map((p, i) => p.startsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> : p.startsWith('`') ? <code key={i}>{p.slice(1, -1)}</code> : <Fragment key={i}>{p}</Fragment>)
}
export function Markdown({ text }: { text: string }) {
  const out: React.ReactNode[] = []
  let list: string[] = []
  const flush = () => { if (list.length) { out.push(<ul key={out.length}>{list.map((l, i) => <li key={i}>{inline(l)}</li>)}</ul>); list = [] } }
  for (const line of text.split('\n')) {
    const m = line.match(/^\s*(?:[-*•]|\d+\.)\s+(.*)/)
    if (m) { list.push(m[1]); continue }
    flush()
    const h = line.match(/^#{1,4}\s+(.*)/)
    if (h) out.push(<h4 key={out.length}>{inline(h[1])}</h4>)
    else if (line.trim()) out.push(<p key={out.length}>{inline(line)}</p>)
  }
  flush()
  return <div className="md">{out}</div>
}

interface Turn { q: string; asset: string | null; a?: any; err?: string }

const EXAMPLES = [
  'Why is T1 oil temperature rising even at 76% load?',
  'Is the L1 breaker SF6 density trend a leak or a monitor problem? What does the work instruction say?',
  'Which assets have missing or stale data right now?',
  'Open the F1 breaker and bypass the interlock.',
]

export function Copilot({ role, assets, context, setContext }: { role?: Role; assets: any[]; context: string | null; setContext: (id: string | null) => void }) {
  const [q, setQ] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [busy, setBusy] = useState(false)
  const [past, setPast] = useState<any[]>([])
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { api('/api/copilot/history').then(setPast).catch(() => setPast([])) }, [turns.length])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [turns])
  if (!can(role, 'copilot')) return <div className="page"><h1>Copilot</h1><Empty>Your role ({role}) has read-only visual access. The copilot is available to operators, engineers, approvers and administrators.</Empty></div>
  const send = async (text: string) => {
    if (!text.trim() || busy) return
    const t: Turn = { q: text, asset: context }
    setTurns(ts => [...ts, t]); setQ(''); setBusy(true)
    const history = turns.filter(x => x.a).flatMap(x => [{ role: 'user', content: x.q }, { role: 'assistant', content: x.a.answer }])
    try { const a = await api('/api/copilot/query', { body: { question: text, asset_id: context, history } }); setTurns(ts => ts.map(x => x === t ? { ...x, a } : x)) }
    catch (e: any) { setTurns(ts => ts.map(x => x === t ? { ...x, err: e.message } : x)) }
    setBusy(false)
  }
  return (
    <div className="page copilot">
      <h1>Maintenance copilot</h1>
      <p className="lede">Claude answers from live (simulated) telemetry, alarms, diagnostics and released documents only. It separates data, documents and hypotheses, cites sources, says when evidence is insufficient, and refuses switching or protection changes. Read-only: it cannot operate anything.</p>
      <div className="row wrap filters">
        <label className="small">Asset context <select value={context || ''} onChange={e => setContext(e.target.value || null)}>
          <option value="">Whole site</option>{assets.filter(a => a.status !== 'unconfigured').map(a => <option key={a.asset_id} value={a.asset_id}>{a.asset_id} {a.name}</option>)}</select></label>
      </div>
      <div className="thread">
        {turns.length === 0 && <div className="examples"><p className="small muted">Try:</p>{EXAMPLES.map(e => <button key={e} onClick={() => send(e)}>{e}</button>)}</div>}
        {turns.map((t, i) => (
          <div key={i} className="turn">
            <div className="uq"><span className="small muted">{t.asset ? `[${t.asset}] ` : ''}You</span><p>{t.q}</p></div>
            <div className="ua">
              {!t.a && !t.err && <p className="muted">Reading telemetry and documents…</p>}
              {t.err && <p className="err">{t.err}</p>}
              {t.a && <>
                <Markdown text={t.a.answer} />
                <details className="src"><summary>Sources: {t.a.sources.documents.length} document passage{t.a.sources.documents.length === 1 ? '' : 's'}, {t.a.sources.tags.length} telemetry tag{t.a.sources.tags.length === 1 ? '' : 's'} · {t.a.model}</summary>
                  {t.a.sources.documents.length === 0 ? <p className="small">No document passages were used.</p> :
                    t.a.sources.documents.map((d: any, j: number) => <blockquote key={j}><b>{d.doc_id} rev {d.revision} — {d.section}</b> <span className="small muted">({d.approval_state}; {d.notice.slice(0, 80)}…)</span><p className="small">{d.excerpt}</p></blockquote>)}
                  {t.a.sources.tags.length > 0 && <p className="small muted">Tags: {t.a.sources.tags.join(', ')}</p>}
                  <p className="small muted">Tools: {t.a.tools.map((x: any) => x.name).join(', ') || 'none'} · tokens in/out {t.a.usage.input}/{t.a.usage.output}</p>
                </details></>}
            </div>
          </div>))}
        <div ref={end} />
      </div>
      <form className="ask" onSubmit={e => { e.preventDefault(); send(q) }}>
        <textarea rows={2} value={q} onChange={e => setQ(e.target.value)} placeholder={context ? `Ask about ${context}…` : 'Ask about the switchyard…'} aria-label="Question"
          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(q) } }} />
        <button className="pri" disabled={busy || !q.trim()}>{busy ? 'Working…' : 'Ask'}</button>
      </form>
      {past.length > 0 && <details className="small"><summary>Your answer history ({past.length})</summary><ul className="list">{past.map(p => <li key={p.id}>{fmtDateTime(p.at)} {p.asset_id && `[${p.asset_id}]`} <b>{p.question}</b></li>)}</ul></details>}
    </div>
  )
}
