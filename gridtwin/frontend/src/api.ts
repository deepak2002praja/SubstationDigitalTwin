export type Role = 'viewer' | 'operator' | 'engineer' | 'approver' | 'admin' | 'auditor'
export interface User { user_id: string; name: string; role: Role; token?: string }

let token = sessionStorage.getItem('gt-token') || ''
export const setToken = (t: string) => { token = t; sessionStorage.setItem('gt-token', t) }
export const getToken = () => token

export class ApiError extends Error { constructor(public status: number, msg: string) { super(msg) } }

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const r = await fetch(path, {
    method: opts.method || (opts.body !== undefined ? 'POST' : 'GET'),
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  })
  if (!r.ok) {
    let msg = r.statusText
    try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail) } catch { /* keep */ }
    throw new ApiError(r.status, msg)
  }
  return r.json()
}

export interface Latest {
  tag_id: string; asset_id: string; parameter_id: string; component: string; value: number | string; unit: string
  quality: 'GOOD' | 'UNCERTAIN' | 'INVALID' | 'STALE'; source_quality: string; observed_at: number; received_at: number
  age_s: number; source: string; simulated: boolean
}
export interface Health { index: number | null; label: string }
export interface AssetRow {
  asset_id: string; name: string; class: string; class_name: string; bay_id: string; bay_name: string; voltage_level: string
  model_node: string | null; switchable: boolean; status: string; coverage: number | null; health: Health; position: string | null
}
export interface Alert {
  alert_id: number; tag_id: string; asset_id: string; asset_name: string; parameter_id: string; rule_id: string; rule_version: string
  severity: 'critical' | 'abnormal' | 'warning'; category: string; title: string; state: string; active: number; stale: number
  raised_at: number; last_seen: number; cleared_at: number | null; count: number; correlation_id: number | null
  evidence: Record<string, unknown>; work_id: number | null
}
export interface Tick {
  type: 'tick'; ts: number; alert_version: number; kpis: Record<string, any>; status: Record<string, string>
  breakers: Record<string, string>; active_scenarios: string[]
}

export const can = (role: Role | undefined, action: string): boolean => {
  const m: Record<string, Role[]> = {
    acknowledge: ['operator', 'engineer', 'admin'], investigate: ['engineer'], close: ['engineer'],
    comment: ['operator', 'engineer', 'approver', 'admin'], review: ['engineer', 'approver'], work: ['engineer'],
    approve: ['approver'], copilot: ['operator', 'engineer', 'approver', 'admin'], sim: ['admin'],
    audit: ['auditor', 'admin'], limits: ['engineer', 'approver', 'admin'], export: ['engineer', 'approver', 'admin', 'auditor'], admin: ['admin'],
  }
  return !!role && (role === 'admin' || (m[action] || []).includes(role))
}

export const fmtTime = (t?: number | null) => t ? new Date(t * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '–'
export const fmtDateTime = (t?: number | null) => t ? new Date(t * 1000).toLocaleString([], { dateStyle: 'short', timeStyle: 'medium' }) : '–'
export const fmtUtc = (t?: number | null) => t ? new Date(t * 1000).toISOString().replace('T', ' ').slice(0, 19) + ' UTC' : '–'
export function fmtVal(v: unknown, unit = '', d?: number) {
  if (v === null || v === undefined) return '–'
  if (typeof v === 'number') {
    const dd = d ?? (Number.isInteger(v) ? 0 : Math.abs(v) >= 100 ? 1 : Math.abs(v) >= 10 ? 2 : 3)
    return `${v.toFixed(dd)}${unit ? ' ' + unit : ''}`
  }
  return String(v)
}
export const fmtAge = (s: number) => s < 90 ? `${Math.round(s)} s ago` : s < 5400 ? `${Math.round(s / 60)} min ago` : `${(s / 3600).toFixed(1)} h ago`
