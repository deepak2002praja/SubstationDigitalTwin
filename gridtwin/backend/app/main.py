"""SIXDX GridTwin AI - platform API (read-only towards the field).

REST for assets, telemetry, history, alerts, diagnostics, documents, work and copilot;
WebSocket for live updates. There are no field-control endpoints: simulation controls only
change the demo signal generator.
"""
import asyncio
import csv
import io
import json
import math
import secrets
import time
from pathlib import Path

import anthropic
from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import copilot, db, diagnostics, docs
from .alerts import ENGINE, PROFILE
from .assets import ASSETS, SITE
from .catalogue import CATALOGUE
from .simulator import SCENARIOS, SIM, TICK_S
from .telemetry import STORE

ROOT = Path(__file__).resolve().parents[2]
app = FastAPI(title="SIXDX GridTwin AI", version="0.1.0-demo")

# ---------------------------------------------------------------- auth (demo)
ROLES = {"admin": "Administrator (full access)", "engineer": "Maintenance engineer", "approver": "Safety/engineering approver",
         "operator": "Operator", "viewer": "Viewer (read only)", "auditor": "Auditor"}
TOKENS: dict[str, dict] = {}

# One built-in account. Administrators add further users in Admin -> Users.
if not db.q("SELECT 1 FROM users LIMIT 1"):
    db.x("INSERT INTO users(user_id,name,role,created_at,created_by) VALUES('sixdx','SIXDX','admin',?, 'system')", (time.time(),))


def get_user(uid):
    r = db.q("SELECT user_id, name, role FROM users WHERE user_id=?", (uid,))
    return r[0] if r else None


def allowed(u, roles) -> bool:
    """Administrators have full access; other roles only what the action lists."""
    return u["role"] == "admin" or u["role"] in roles


def user(authorization: str = Header(default="")):
    tok = authorization.removeprefix("Bearer ").strip()
    u = TOKENS.get(tok)
    if not u:
        raise HTTPException(401, "Sign in required")
    return u


def need(*roles):
    def dep(u=Depends(user)):
        if not allowed(u, roles):
            raise HTTPException(403, f"Role '{u['role']}' is not permitted to do this")
        return u
    return dep


class Login(BaseModel):
    user_id: str


@app.get("/api/users")
def users():
    return db.q("SELECT user_id, name, role, created_at, created_by FROM users ORDER BY created_at")


@app.get("/api/roles")
def roles():
    return ROLES


class UserIn(BaseModel):
    name: str
    role: str


@app.post("/api/users")
def user_add(body: UserIn, u=Depends(need("admin"))):
    name = body.name.strip()
    if not name or len(name) > 60:
        raise HTTPException(400, "Enter a name (up to 60 characters)")
    if body.role not in ROLES:
        raise HTTPException(400, "Unknown role")
    uid = "".join(c for c in name.lower() if c.isalnum()) or "user"
    base, i = uid, 2
    while get_user(uid):
        uid, i = f"{base}{i}", i + 1
    db.x("INSERT INTO users(user_id,name,role,created_at,created_by) VALUES(?,?,?,?,?)", (uid, name, body.role, time.time(), u["user_id"]))
    db.audit(u["user_id"], u["role"], "user.add", uid, {"name": name, "role": body.role})
    return get_user(uid)


@app.delete("/api/users/{uid}")
def user_remove(uid: str, u=Depends(need("admin"))):
    t = get_user(uid)
    if not t:
        raise HTTPException(404, "Unknown user")
    if uid == u["user_id"]:
        raise HTTPException(400, "You cannot remove the account you are signed in with")
    if t["role"] == "admin" and len(db.q("SELECT 1 FROM users WHERE role='admin'")) <= 1:
        raise HTTPException(400, "At least one administrator must remain")
    db.x("DELETE FROM users WHERE user_id=?", (uid,))
    for k in [k for k, v in TOKENS.items() if v["user_id"] == uid]:
        del TOKENS[k]
    db.audit(u["user_id"], u["role"], "user.remove", uid, t)
    return {"ok": True}


@app.post("/api/login")
def login(body: Login):
    t = get_user(body.user_id)
    if not t:
        raise HTTPException(404, "Unknown user")
    tok = secrets.token_urlsafe(24)
    TOKENS[tok] = dict(t)
    db.audit(t["user_id"], t["role"], "login")
    return {"token": tok, **TOKENS[tok]}


# ---------------------------------------------------------------- status / health
SEV_ORDER = ["critical", "abnormal", "warning"]


def open_alerts():
    return db.q("SELECT * FROM alerts WHERE state!='closed'")


def asset_status(a, alerts_by_asset, work_assets):
    """Visual status (green/yellow/orange/red/blue/gray) kept separate from switch position."""
    vals = STORE.for_asset(a["asset_id"])
    configured = [p for p in a["parameters"] if CATALOGUE[p]["configured"]]
    active = [x for x in alerts_by_asset.get(a["asset_id"], []) if x["active"] and x["category"] != "data_quality"]
    sev = next((s for s in SEV_ORDER if any(x["severity"] == s for x in active)), None)
    expected = sum(len([1]) if p != "P052" else 7 for p in configured)
    fresh = sum(1 for v in vals if v["quality"] in ("GOOD", "UNCERTAIN"))
    p1 = [v for v in vals if CATALOGUE[v["parameter_id"]]["priority"] == "P1"]
    p1_expected = sum(1 for p in configured if CATALOGUE[p]["priority"] == "P1")
    p1_fresh = sum(1 for v in p1 if v["quality"] in ("GOOD", "UNCERTAIN"))
    coverage = round(100 * fresh / expected) if expected else None
    if not configured:
        status = "unconfigured"
    elif sev:
        status = sev
    elif fresh < expected:
        status = "stale"
    elif a["asset_id"] in work_assets:
        status = "maintenance"
    else:
        status = "normal"
    if not configured:
        health = {"index": None, "label": "No configured monitoring"}
    elif p1_fresh < p1_expected:
        health = {"index": None, "label": "Insufficient data (critical P1 data missing)"}
    else:
        pen = sum({"critical": 60, "abnormal": 35, "warning": 15}[x["severity"]] for x in active)
        idx = max(0, 100 - pen)
        health = {"index": idx, "label": "Good" if idx >= 85 else "Watch" if idx >= 60 else "Poor"}
    return {"status": status, "coverage": coverage, "health": health,
            "position": next((v["value"] for v in vals if v["parameter_id"] in ("P014", "P017")), None)}


def all_status():
    al = open_alerts()
    by = {}
    for x in al:
        by.setdefault(x["asset_id"], []).append(x)
    work_assets = {w["asset_id"] for w in db.q("SELECT asset_id FROM work WHERE state='approved'")}
    return {aid: asset_status(a, by, work_assets) for aid, a in ASSETS.items()}


def kpis():
    def v(a, p):
        return STORE.get(a, p)

    def num(a, p):
        x = STORE.value(a, p)
        return x

    pin = [num("L1-CT", "P031"), num("L2-CT", "P031")]
    bus = num("BUS1", "P001")
    return {
        "power_in_mw": sum(pin) if None not in pin else None,
        "t1_loading_pct": num("T1", "P036"), "t2_loading_pct": num("T2", "P036"),
        "bus132_kv": bus * math.sqrt(3) if bus is not None else None,
        "frequency_hz": num("BUS1", "P007"), "dc_v": num("DCDB", "P026"), "ambient_c": num("WS-01", "P066"),
        "t1_oil_c": num("T1", "P021"),
        "quality": {k: (v(a, p) or {}).get("quality", "NO DATA") for k, (a, p) in
                    {"power_in_mw": ("L1-CT", "P031"), "t1_oil_c": ("T1", "P021"), "ambient_c": ("WS-01", "P066"),
                     "dc_v": ("DCDB", "P026"), "frequency_hz": ("BUS1", "P007")}.items()},
    }


# ---------------------------------------------------------------- read APIs
@app.get("/api/meta")
def meta(u=Depends(user)):
    return {"site": SITE, "simulated": True, "threshold_profile": PROFILE, "diagnostic_rules": diagnostics.RULE_VERSION,
            "copilot_model": copilot.MODEL, "scenarios": SCENARIOS, "active_scenarios": list(SIM.active),
            "ingest_stats": STORE.stats, "now": time.time()}


@app.get("/api/catalogue")
def catalogue(u=Depends(user)):
    tags = STORE.all_views()
    counts = {}
    for t in tags:
        counts[t["parameter_id"]] = counts.get(t["parameter_id"], 0) + 1
    return [p | {"tag_count": counts.get(p["parameter_id"], 0),
                 "asset_count": sum(1 for a in ASSETS.values() if p["parameter_id"] in a["parameters"])} for p in CATALOGUE.values()]


@app.get("/api/assets")
def assets(u=Depends(user)):
    st = all_status()
    return [{k: a[k] for k in ("asset_id", "name", "class", "class_name", "bay_id", "bay_name", "voltage_level", "model_node", "switchable")}
            | st[a["asset_id"]] for a in ASSETS.values()]


@app.get("/api/assets/{asset_id}")
def asset(asset_id: str, u=Depends(user)):
    a = ASSETS.get(asset_id)
    if not a:
        raise HTTPException(404, "Unknown asset (no data is shown for unmapped nodes)")
    vals = {v["tag_id"]: v for v in STORE.for_asset(asset_id)}
    params = []
    for pid in a["parameters"]:
        p = CATALOGUE[pid]
        comps = ["H2", "CH4", "C2H2", "C2H4", "C2H6", "CO", "CO2"] if pid == "P052" else [""]
        for c in comps:
            tid = f"{asset_id}.{pid}" + (f".{c}" if c else "")
            params.append({"parameter_id": pid, "name": p["name"] + (f" — {c}" if c else ""), "priority": p["priority"],
                           "unit": p["unit"], "configured": p["configured"], "cadence": p["cadence"], "source_type": p["source_type"],
                           "component": c, "latest": vals.get(tid), "data_type": p["data_type"],
                           "limit": ENGINE.limits.get(tid)})
    cls = a["class"]
    al = db.q("SELECT * FROM alerts WHERE asset_id=? ORDER BY raised_at DESC LIMIT 50", (asset_id,))
    work = db.q("SELECT * FROM work WHERE asset_id=? ORDER BY created_at DESC", (asset_id,))
    rel_docs = [d for d in docs.catalog(u["role"]) if cls in d["asset_classes"]]
    diag = [r for r in diagnostics.run_all() if r["asset_id"] == asset_id]
    return a | {"status": all_status()[asset_id], "params": params, "alerts": al, "work": work, "documents": rel_docs,
                "diagnostics": diag, "generic_model": True}


@app.get("/api/assets/{asset_id}/telemetry")
def telemetry(asset_id: str, u=Depends(user)):
    if asset_id not in ASSETS:
        raise HTTPException(404, "Unknown asset")
    return STORE.for_asset(asset_id)


@app.get("/api/assets/{asset_id}/history")
def history(asset_id: str, parameter_id: str, minutes: int = Query(30, ge=1, le=360), component: str = "", u=Depends(user)):
    if asset_id not in ASSETS or parameter_id not in CATALOGUE:
        raise HTTPException(404, "Unknown asset or parameter")
    rows = diagnostics.history(asset_id, parameter_id, minutes, component)
    nums = [r["v"] for r in rows if r["v"] is not None]
    stats = {"min": min(nums), "max": max(nums), "mean": sum(nums) / len(nums)} if nums else None
    ev = db.q("SELECT alert_id, severity, title, raised_at FROM alerts WHERE asset_id=? AND raised_at>=?",
              (asset_id, time.time() - minutes * 60))
    return {"asset_id": asset_id, "parameter_id": parameter_id, "unit": CATALOGUE[parameter_id]["unit"], "component": component,
            "samples": rows, "stats": stats, "events": ev, "gap_s": 60}


@app.get("/api/export/history.csv")
def export(asset_id: str, parameter_id: str, minutes: int = 60, u=Depends(need("engineer", "approver", "admin", "auditor"))):
    rows = diagnostics.history(asset_id, parameter_id, minutes)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["observed_at_utc", "asset_id", "parameter_id", "value", "state", "unit", "quality", "simulated"])
    for r in rows:
        w.writerow([time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(r["t"])), asset_id, parameter_id, r["v"], r["s"],
                    CATALOGUE[parameter_id]["unit"], r["q"], "true"])
    db.audit(u["user_id"], u["role"], "export", f"{asset_id}.{parameter_id}", {"minutes": minutes})
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f"attachment; filename={asset_id}_{parameter_id}.csv"})


@app.get("/api/overview")
def overview(u=Depends(user)):
    st = all_status()
    counts = {}
    for s in st.values():
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    al = open_alerts()
    return {"kpis": kpis(), "status_counts": counts, "simulated": True, "last_update": time.time(),
            "alerts": {"open": len(al), "active": sum(1 for a in al if a["active"]),
                       "by_severity": {s: sum(1 for a in al if a["severity"] == s and a["active"]) for s in SEV_ORDER},
                       "unacknowledged": sum(1 for a in al if a["state"] == "raised")},
            "health": [{"asset_id": k, "name": ASSETS[k]["name"], **v["health"], "coverage": v["coverage"], "status": v["status"]}
                       for k, v in st.items() if ASSETS[k]["class"] in ("TR", "CB", "GIS", "DS", "CT", "BUS", "DCBUS")]}


# ---------------------------------------------------------------- alerts
@app.get("/api/alerts")
def alerts(state: str = "", severity: str = "", asset_id: str = "", category: str = "", include_closed: bool = False, u=Depends(user)):
    sql, args = "SELECT * FROM alerts WHERE 1=1", []
    if not include_closed:
        sql += " AND state!='closed'"
    for col, val in (("state", state), ("severity", severity), ("asset_id", asset_id), ("category", category)):
        if val:
            sql += f" AND {col}=?"
            args.append(val)
    rows = db.q(sql + " ORDER BY raised_at DESC LIMIT 500", args)
    for r in rows:
        r["asset_name"] = ASSETS.get(r["asset_id"], {}).get("name", r["asset_id"])
        r["evidence"] = json.loads(r["evidence"] or "{}")
    return rows


@app.get("/api/alerts/{aid}/events")
def alert_events(aid: int, u=Depends(user)):
    return db.q("SELECT * FROM alert_events WHERE alert_id=? ORDER BY at", (aid,))


class Transition(BaseModel):
    action: str
    comment: str = ""


ACTION_ROLES = {"acknowledge": ("operator", "engineer", "admin"), "investigate": ("engineer",), "close": ("engineer",),
                "comment": ("operator", "engineer", "approver", "admin")}


@app.post("/api/alerts/{aid}/ack")
def ack(aid: int, u=Depends(need(*ACTION_ROLES["acknowledge"]))):
    return transition(aid, Transition(action="acknowledge"), u)


@app.post("/api/alerts/{aid}/transition")
def transition_ep(aid: int, body: Transition, u=Depends(user)):
    return transition(aid, body, u)


def transition(aid, body, u):
    if body.action not in ACTION_ROLES:
        raise HTTPException(400, "Unknown action")
    if not allowed(u, ACTION_ROLES[body.action]):
        raise HTTPException(403, f"Role '{u['role']}' cannot {body.action} alerts")
    try:
        if body.action == "comment":
            ENGINE.comment(aid, u["user_id"], body.comment)
            to = None
        else:
            to = ENGINE.transition(aid, body.action, u["user_id"], body.comment)
    except KeyError:
        raise HTTPException(404, "Alert not found")
    except ValueError as e:
        raise HTTPException(409, str(e))
    db.audit(u["user_id"], u["role"], f"alert.{body.action}", str(aid), {"comment": body.comment})
    return {"alert_id": aid, "state": to}


# ---------------------------------------------------------------- diagnostics
@app.get("/api/diagnostics")
def diags(u=Depends(user)):
    return diagnostics.run_all()


class Review(BaseModel):
    status: str
    comment: str = ""
    failure_label: str | None = None


@app.post("/api/diagnostics/{key}/review")
def review(key: str, body: Review, u=Depends(need("engineer", "approver"))):
    try:
        diagnostics.review(key, u["user_id"], body.status, body.comment, body.failure_label)
    except ValueError as e:
        raise HTTPException(400, str(e))
    db.audit(u["user_id"], u["role"], "diagnostic.review", key, body.model_dump())
    return {"ok": True}


# ---------------------------------------------------------------- user-set component limits
class LimitIn(BaseModel):
    asset_id: str
    parameter_id: str
    component: str = ""
    min: float | None = None
    max: float | None = None
    comment: str = ""


LIMIT_ROLES = ("engineer", "approver", "admin")


@app.get("/api/limits")
def limits_list(u=Depends(user)):
    out = []
    for r in db.q("SELECT * FROM limits ORDER BY asset_id, parameter_id"):
        v = STORE.get(r["asset_id"], r["parameter_id"], r["component"] or "")
        state = "unknown"
        if v and v["quality"] not in ("STALE", "INVALID") and isinstance(v["value"], (int, float)):
            state = "alarm" if r["max"] is not None and v["value"] > r["max"] else \
                    "warning" if r["min"] is not None and v["value"] < r["min"] else "ok"
        out.append(r | {"asset_name": ASSETS[r["asset_id"]]["name"] if r["asset_id"] in ASSETS else r["asset_id"],
                        "name": CATALOGUE[r["parameter_id"]]["name"], "unit": CATALOGUE[r["parameter_id"]]["unit"],
                        "latest": STORE.get(r["asset_id"], r["parameter_id"], r["component"] or ""), "state": state})
    return out


@app.put("/api/limits")
def limits_set(body: LimitIn, u=Depends(need(*LIMIT_ROLES))):
    a = ASSETS.get(body.asset_id)
    if not a or body.parameter_id not in a["parameters"]:
        raise HTTPException(404, "Unknown asset or parameter")
    if CATALOGUE[body.parameter_id]["data_type"] == "state":
        raise HTTPException(400, "Limits apply to measured values only")
    if body.min is None and body.max is None:
        raise HTTPException(400, "Enter a min, a max or both")
    if body.min is not None and body.max is not None and body.min >= body.max:
        raise HTTPException(400, "Min must be lower than max")
    tid = f"{body.asset_id}.{body.parameter_id}" + (f".{body.component}" if body.component else "")
    db.x("INSERT OR REPLACE INTO limits(tag_id,asset_id,parameter_id,component,min,max,set_by,set_at,comment) VALUES(?,?,?,?,?,?,?,?,?)",
         (tid, body.asset_id, body.parameter_id, body.component, body.min, body.max, u["user_id"], time.time(), body.comment))
    ENGINE.reload_limits()
    db.audit(u["user_id"], u["role"], "limit.set", tid, body.model_dump())
    return {"tag_id": tid}


@app.delete("/api/limits/{tag_id}")
def limits_delete(tag_id: str, u=Depends(need(*LIMIT_ROLES))):
    db.x("DELETE FROM limits WHERE tag_id=?", (tag_id,))
    ENGINE.reload_limits()
    db.audit(u["user_id"], u["role"], "limit.remove", tag_id)
    return {"ok": True}


# ---------------------------------------------------------------- documents & copilot
@app.get("/api/documents")
def documents(u=Depends(user)):
    return docs.catalog(u["role"])


class CopilotQuery(BaseModel):
    question: str
    asset_id: str | None = None
    history: list[dict] = []


@app.post("/api/copilot/query")
async def copilot_query(body: CopilotQuery, u=Depends(need("operator", "engineer", "approver", "admin"))):
    db.audit(u["user_id"], u["role"], "copilot.query", body.asset_id or "", {"question": body.question[:500]})
    try:
        return await asyncio.to_thread(copilot.ask, body.question, body.asset_id, body.history, u["user_id"], u["role"])
    except anthropic.AuthenticationError:
        raise HTTPException(503, "Claude API credentials are missing or invalid on the server. Run `ant auth login` or set "
                                 "ANTHROPIC_API_KEY, then restart the backend.")
    except TypeError as e:
        if "authentication" in str(e).lower() or "api_key" in str(e).lower():
            raise HTTPException(503, "Claude API credentials are not configured on the server. Run `ant auth login` or set "
                                     "ANTHROPIC_API_KEY, then restart the backend.")
        raise
    except anthropic.APIConnectionError:
        raise HTTPException(503, "Cannot reach the Claude API (network). The rest of the platform keeps working.")
    except anthropic.APIStatusError as e:
        raise HTTPException(502, f"Claude API error {e.status_code}: {e.message}")


@app.get("/api/copilot/history")
def copilot_history(u=Depends(user)):
    return db.q("SELECT id, at, actor, asset_id, question, answer, model, sources FROM copilot_log WHERE actor=? ORDER BY id DESC LIMIT 30",
                (u["user_id"],))


# ---------------------------------------------------------------- work requests
class WorkIn(BaseModel):
    asset_id: str
    title: str
    severity: str = "warning"
    summary: str = ""
    evidence: list | dict | None = None
    docs: list[str] = []
    inspection: str = ""
    alert_id: int | None = None
    diagnostic_key: str | None = None


@app.get("/api/work")
def work_list(u=Depends(user)):
    return db.q("SELECT * FROM work ORDER BY created_at DESC")


@app.post("/api/work")
def work_create(body: WorkIn, u=Depends(need("engineer"))):
    if body.asset_id not in ASSETS:
        raise HTTPException(404, "Unknown asset")
    wid = db.x("INSERT INTO work(asset_id,title,severity,summary,evidence,docs,inspection,state,created_by,created_at,alert_id,diagnostic_id) "
               "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (body.asset_id, body.title, body.severity, body.summary, json.dumps(body.evidence),
                                                   json.dumps(body.docs), body.inspection, "draft", u["user_id"], time.time(),
                                                   body.alert_id, body.diagnostic_key))
    if body.alert_id:
        db.x("UPDATE alerts SET work_id=? WHERE alert_id=?", (wid, body.alert_id))
    db.audit(u["user_id"], u["role"], "work.create", str(wid), body.model_dump())
    return {"work_id": wid, "state": "draft"}


class Decision(BaseModel):
    action: str  # submit | approve | reject | close
    comment: str = ""


WORK_FLOW = {"submit": ({"draft", "rejected"}, "submitted", ("engineer",)), "approve": ({"submitted"}, "approved", ("approver",)),
             "reject": ({"submitted"}, "rejected", ("approver",)), "close": ({"approved"}, "closed", ("engineer",))}


@app.post("/api/work/{wid}/decision")
def work_decision(wid: int, body: Decision, u=Depends(user)):
    if body.action not in WORK_FLOW:
        raise HTTPException(400, "Unknown action")
    frm, to, roles = WORK_FLOW[body.action]
    if not allowed(u, roles):
        raise HTTPException(403, f"Role '{u['role']}' cannot {body.action} work requests")
    w = db.q("SELECT * FROM work WHERE work_id=?", (wid,))
    if not w:
        raise HTTPException(404, "Not found")
    if w[0]["state"] not in frm:
        raise HTTPException(409, f"Cannot {body.action} a request that is {w[0]['state']}")
    if body.action in ("reject", "close") and not body.comment.strip():
        raise HTTPException(409, "A comment is required")
    if body.action in ("approve", "reject"):
        db.x("UPDATE work SET state=?, reviewer=?, decided_at=?, decision_comment=? WHERE work_id=?",
             (to, u["user_id"], time.time(), body.comment, wid))
    else:
        db.x("UPDATE work SET state=?, inspection=COALESCE(inspection,'') || ? WHERE work_id=?",
             (to, ("\n[closure] " + body.comment) if body.comment else "", wid))
    db.audit(u["user_id"], u["role"], f"work.{body.action}", str(wid), {"comment": body.comment})
    return {"work_id": wid, "state": to}


# ---------------------------------------------------------------- admin / simulation / audit
class Scenario(BaseModel):
    name: str
    action: str  # start | stop


@app.post("/api/sim/scenario")
def scenario(body: Scenario, u=Depends(need("admin"))):
    if body.name == "all" and body.action == "stop":
        SIM.reset()
    elif body.name not in SCENARIOS:
        raise HTTPException(404, "Unknown scenario")
    elif body.action == "start":
        SIM.start(body.name)
    else:
        SIM.stop(body.name)
    db.audit(u["user_id"], u["role"], f"sim.{body.action}", body.name)
    return {"active": list(SIM.active)}


@app.get("/api/admin/adapters")
def adapters(u=Depends(need("admin"))):
    views = STORE.all_views()
    q = {}
    for v in views:
        q[v["quality"]] = q.get(v["quality"], 0) + 1
    return {"adapters": [{"id": "SIM-01", "type": "Simulated telemetry (demo)", "protocol": "in-process", "write_functions": False,
                          "status": "running", "tags": len(views), "quality": q, "stats": STORE.stats}],
            "threshold_profile": PROFILE, "rule_version": diagnostics.RULE_VERSION}


@app.get("/api/audit")
def audit_log(u=Depends(need("auditor", "admin"))):
    return db.q("SELECT * FROM audit ORDER BY id DESC LIMIT 300")


# ---------------------------------------------------------------- live
CLIENTS: set[WebSocket] = set()


def snapshot():
    return {"type": "tick", "ts": time.time(), "alert_version": ENGINE.version, "kpis": kpis(),
            "status": {k: v["status"] for k, v in all_status().items()}, "breakers": SIM.breaker_states(),
            "active_scenarios": list(SIM.active)}


@app.websocket("/ws")
async def ws(sock: WebSocket):
    tok = sock.query_params.get("token", "")
    if tok not in TOKENS:
        await sock.close(code=4401)
        return
    await sock.accept()
    CLIENTS.add(sock)
    try:
        await sock.send_text(json.dumps(snapshot(), default=str))
        while True:
            await sock.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        CLIENTS.discard(sock)


async def loop():
    n = 0
    while True:
        t0 = time.time()
        try:
            await asyncio.to_thread(SIM.step)
            await asyncio.to_thread(ENGINE.evaluate)
            if CLIENTS:
                msg = json.dumps(await asyncio.to_thread(snapshot), default=str)
                for c in list(CLIENTS):
                    try:
                        await c.send_text(msg)
                    except Exception:
                        CLIENTS.discard(c)
            n += 1
            if n % 300 == 0:
                await asyncio.to_thread(STORE.prune)
        except Exception as e:  # keep the platform alive; surface in logs
            print("loop error:", repr(e))
        await asyncio.sleep(max(0.1, TICK_S - (time.time() - t0)))


@app.on_event("startup")
async def startup():
    db.conn()
    asyncio.create_task(loop())


# ---------------------------------------------------------------- static frontend + twin
app.mount("/twin", StaticFiles(directory=ROOT / "twin", html=True), name="twin")
DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if path and f.is_file() else DIST / "index.html")
