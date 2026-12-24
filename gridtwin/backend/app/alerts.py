"""Alert engine: versioned threshold profile, persistence, hysteresis, lifecycle and audit.

Lifecycle: raised -> acknowledged -> investigating -> closed, with actor/time/comment in
alert_events (append-only). Alerts never clear silently on stale data; a cleared condition
leaves the alert open until a person closes it. Platform acknowledgement does not acknowledge
or reset any protection system.
"""
import json
import math
import time

from . import db
from .assets import ASSETS
from .catalogue import CATALOGUE
from .telemetry import STORE

PROFILE = {
    "version": "demo-v1",
    "approved": False,
    "note": "SIMULATED demo thresholds. Not approved by the client's qualified electrical team.",
}
SEV_RANK = {"critical": 3, "abnormal": 2, "warning": 1}

# numeric rules: (param, levels[(severity, op, limit)], persistence_s, hysteresis)
NUM_RULES = {
    "P021": ([("critical", ">=", 85), ("abnormal", ">=", 80), ("warning", ">=", 75)], 10, 2),
    "P022": ([("critical", ">=", 105), ("abnormal", ">=", 98), ("warning", ">=", 90)], 10, 2),
    "P023": ([("warning", "<=", 40), ("warning", ">=", 92)], 30, 1),
    "P036": ([("critical", ">=", 100), ("warning", ">=", 90)], 20, 2),
    "P019": ([("critical", "<=", 32.5), ("warning", "<=", 34.0)], 6, 0.2),
    "P046": ([("warning", ">=", 0.5)], 30, 0.1),
    "P026": ([("critical", "<=", 200), ("warning", "<=", 215), ("warning", ">=", 250)], 6, 1),
    "P007": ([("critical", "<=", 49.0), ("critical", ">=", 51.0), ("warning", "<=", 49.5), ("warning", ">=", 50.5)], 4, 0.05),
    "P066": ([("warning", ">=", 45)], 60, 1),
    "P076": ([("critical", ">=", 150), ("warning", ">=", 50)], 30, 5),
}
# rise above ambient (normalised thermal comparison)
DELTA_RULES = {"P049": ([("critical", 45), ("abnormal", 30)], 10, 2), "P048": ([("critical", 45), ("abnormal", 30)], 10, 2)}
# discrete states: value -> severity (source-native, no added persistence)
STATE_RULES = {
    "P008": {"active": "critical"}, "P009": {"active": "critical"}, "P010": {"alarm": "abnormal"},
    "P011": {"alarm": "abnormal"}, "P012": {"trip": "critical"}, "P013": {"trip": "critical"},
    "P014": {"intermediate": "abnormal", "unknown": "abnormal"}, "P015": {"fault": "critical"},
    "P016": {"trip": "critical"}, "P017": {"intermediate": "abnormal", "unknown": "abnormal"},
    "P018": {"intermediate": "abnormal", "unknown": "abnormal"}, "P020": {"active": "critical"},
    "P024": {"alarm": "abnormal", "trip": "critical"}, "P025": {"operated": "critical"},
    "P027": {"fault": "critical"}, "P028": {"fire": "critical"}, "P029": {"unknown": "warning"},
    "P030": {"fault": "abnormal"}, "P054": {"fault": "abnormal"}, "P087": {"offline": "abnormal"},
}
VOLT_PARAMS = ("P001", "P002", "P003")


LIMIT_PERSIST_S = 4  # value must stay outside the user limit this long before an alert is raised


def _cmp(v, op, lim):
    return v >= lim if op == ">=" else v <= lim


class Engine:
    def __init__(self):
        self.pending: dict[tuple, float] = {}  # (tag, rule, sev) -> first time condition true
        self.version = 0  # bumps when any alert changes (for live push)
        self.stale_tags: set[str] = set()
        self.limits: dict[str, dict] = {}
        self.reload_limits()

    def reload_limits(self):
        """User-set per-component limits: above max -> critical alarm, below min -> warning."""
        self.limits = {r["tag_id"]: r for r in db.q("SELECT * FROM limits")}

    def _user_limit(self, v, now, seen):
        lim = self.limits.get(v["tag_id"])
        if not lim or not isinstance(v["value"], (int, float)):
            return
        val, lo, hi = v["value"], lim["min"], lim["max"]
        rule = f"UL-{v['parameter_id']}"
        name = CATALOGUE[v["parameter_id"]]["name"]
        unit = f" {v['unit']}" if v["unit"] else ""
        hit = None
        if hi is not None and val > hi:
            hit = ("critical", f"ALARM: {name} {val:.2f}{unit} above max {hi:g}{unit}")
        elif lo is not None and val < lo:
            hit = ("warning", f"WARNING: {name} {val:.2f}{unit} below min {lo:g}{unit}")
        if hit:
            sev, text = hit
            seen.add((v["tag_id"], rule))
            first = self.pending.setdefault((v["tag_id"], rule, sev), now)
            if now - first >= LIMIT_PERSIST_S:
                self._raise(v, rule, sev, "threshold", text, {"value": val, "unit": v["unit"], "observed_at": v["observed_at"],
                            "min": lo, "max": hi, "set_by": lim["set_by"], "persistence_s": LIMIT_PERSIST_S,
                            "profile": "user limits"}, now)
            return
        for k in [k for k in self.pending if k[0] == v["tag_id"] and k[1] == rule]:
            del self.pending[k]
        # hysteresis: 1 % of the band (or of the limit) before the condition counts as cleared
        band = abs((hi if hi is not None else 0) - (lo if lo is not None else 0)) or abs(hi or lo or 1)
        h = band * 0.01
        if (hi is not None and val > hi - h) or (lo is not None and val < lo + h):
            seen.add((v["tag_id"], rule))

    # ---- condition evaluation -------------------------------------------
    def _numeric(self, v, now):
        pid = v["parameter_id"]
        val = v["value"]
        if pid in VOLT_PARAMS:
            kv = {"220": 220, "132": 132}.get(ASSETS[v["asset_id"]]["voltage_level"], 132)
            nom = kv / math.sqrt(3)
            levels = [("critical", "<=", nom * 0.85), ("warning", "<=", nom * 0.9), ("warning", ">=", nom * 1.1)]
            persist, hyst = 4, nom * 0.01
        elif pid in DELTA_RULES:
            amb = STORE.value("WS-01", "P066")
            if amb is None:
                return None, None  # cannot normalise without ambient: no verdict
            lv, persist, hyst = DELTA_RULES[pid]
            levels = [(s, ">=", amb + d) for s, d in lv]
        elif pid in NUM_RULES:
            levels, persist, hyst = NUM_RULES[pid]
        else:
            return None, None
        for sev, op, lim in levels:
            if _cmp(val, op, lim):
                return (sev, f"{CATALOGUE[pid]['name']} {val:.2f} {v['unit']} {op} {lim:.2f}", persist), hyst
        return False, (levels, hyst)

    def evaluate(self):
        now = time.time()
        seen_conditions = set()
        for v in STORE.all_views():
            pid = v["parameter_id"]
            tag = v["tag_id"]
            p = CATALOGUE[pid]
            if v["quality"] == "STALE":
                rule = "DQ-STALE"
                seen_conditions.add((tag, rule))
                self._raise(v, rule, "warning", "data_quality", f"No fresh data: {p['name']} ({v['age_s']:.0f} s old)",
                            {"last_value": v["value"], "last_observed_at": v["observed_at"]}, now)
                self._mark_stale(tag, True)
                continue
            self._mark_stale(tag, False)
            if v["quality"] == "INVALID":
                continue
            if p["data_type"] == "state":
                sev = STATE_RULES.get(pid, {}).get(v["value"])
                if sev:
                    rule = f"ST-{pid}"
                    seen_conditions.add((tag, rule))
                    cat = "data_quality" if pid == "P087" else "protection" if pid in ("P008", "P009", "P010", "P011", "P012", "P013", "P015", "P016", "P020", "P024", "P025") else "equipment"
                    self._raise(v, rule, sev, cat, f"{p['name']}: {v['value']}", {"value": v["value"], "observed_at": v["observed_at"]}, now)
                continue
            self._user_limit(v, now, seen_conditions)
            res, extra = self._numeric(v, now)
            if res is None:
                continue
            rule = f"TH-{pid}"
            if res:
                sev, text, persist = res
                key = (tag, rule, sev)
                first = self.pending.setdefault(key, now)
                if now - first >= persist:
                    seen_conditions.add((tag, rule))
                    self._raise(v, rule, sev, "threshold", text, {"value": v["value"], "unit": v["unit"],
                                "observed_at": v["observed_at"], "persistence_s": persist, "profile": PROFILE["version"]}, now)
                else:
                    seen_conditions.add((tag, rule))  # still within persistence: keep existing state
            else:
                for k in [k for k in self.pending if k[0] == tag and k[1] == rule]:
                    del self.pending[k]
                # hysteresis: only clear when clear of every limit by the hysteresis band
                levels, hyst = extra
                if any(_cmp(v["value"] + (-hyst if op == ">=" else hyst), op, lim) for _, op, lim in levels):
                    seen_conditions.add((tag, rule))
        self._clear_missing(seen_conditions, now)

    # ---- persistence -----------------------------------------------------
    def _open(self, tag, rule):
        r = db.q("SELECT * FROM alerts WHERE tag_id=? AND rule_id=? AND state!='closed' ORDER BY alert_id DESC LIMIT 1", (tag, rule))
        return r[0] if r else None

    def _raise(self, v, rule, sev, cat, title, evidence, now):
        cur = self._open(v["tag_id"], rule)
        if cur:
            changes = {"last_seen": now}
            if not cur["active"]:
                changes.update(active=1, count=cur["count"] + 1, cleared_at=None)
                self._event(cur["alert_id"], "system", "re-activated", title)
            if SEV_RANK[sev] > SEV_RANK[cur["severity"]]:
                changes.update(severity=sev, title=title)
                self._event(cur["alert_id"], "system", "escalated", f"{cur['severity']} -> {sev}: {title}")
            if len(changes) > 1:
                self.version += 1
            sets = ",".join(f"{k}=?" for k in changes)
            db.x(f"UPDATE alerts SET {sets} WHERE alert_id=?", (*changes.values(), cur["alert_id"]))
            return
        corr = None
        if v["asset_id"] in ASSETS:
            if cat == "data_quality" and v["asset_id"] == "WS-01":
                gw = db.q("SELECT alert_id FROM alerts WHERE asset_id='GW-01' AND state!='closed' AND active=1 LIMIT 1")
                corr = gw[0]["alert_id"] if gw else None
            if corr is None:
                r = db.q("SELECT alert_id, correlation_id FROM alerts WHERE asset_id=? AND state!='closed' AND active=1 "
                         "AND raised_at>? ORDER BY alert_id LIMIT 1", (v["asset_id"], now - 120))
                corr = (r[0]["correlation_id"] or r[0]["alert_id"]) if r else None
        aid = db.x("INSERT INTO alerts(tag_id,asset_id,parameter_id,rule_id,rule_version,severity,category,title,detail,state,"
                   "active,raised_at,last_seen,count,correlation_id,evidence,simulated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
                   (v["tag_id"], v["asset_id"], v["parameter_id"], rule, PROFILE["version"], sev, cat, title,
                    ASSETS[v["asset_id"]]["name"], "raised", 1, v["observed_at"] if cat != "data_quality" else now, now, 1, corr,
                    json.dumps(evidence)))
        self._event(aid, "system", "raised", title)
        self.version += 1

    def _mark_stale(self, tag, stale):
        if (tag in self.stale_tags) == stale:
            return
        (self.stale_tags.add if stale else self.stale_tags.discard)(tag)
        db.x("UPDATE alerts SET stale=? WHERE tag_id=? AND state!='closed' AND rule_id!='DQ-STALE' AND stale!=?", (1 if stale else 0, tag, 1 if stale else 0))

    def _clear_missing(self, seen, now):
        for a in db.q("SELECT alert_id, tag_id, rule_id, stale FROM alerts WHERE active=1 AND state!='closed'"):
            if (a["tag_id"], a["rule_id"]) in seen or a["stale"]:
                continue  # stale data never clears an alert
            db.x("UPDATE alerts SET active=0, cleared_at=? WHERE alert_id=?", (now, a["alert_id"]))
            self._event(a["alert_id"], "system", "condition cleared", "Alert stays open until closed by a user")
            self.version += 1

    def _event(self, aid, actor, action, comment=""):
        db.x("INSERT INTO alert_events(alert_id,at,actor,action,comment) VALUES(?,?,?,?,?)", (aid, time.time(), actor, action, comment))

    # ---- user lifecycle actions ----------------------------------------------
    TRANSITIONS = {"acknowledge": ({"raised"}, "acknowledged"), "investigate": ({"raised", "acknowledged"}, "investigating"),
                   "close": ({"raised", "acknowledged", "investigating"}, "closed")}

    def transition(self, aid, action, user, comment=""):
        a = db.q("SELECT * FROM alerts WHERE alert_id=?", (aid,))
        if not a:
            raise KeyError("alert not found")
        a = a[0]
        frm, to = self.TRANSITIONS[action]
        if a["state"] not in frm:
            raise ValueError(f"Cannot {action} an alert that is {a['state']}")
        if action == "close":
            if a["active"]:
                raise ValueError("The condition is still present; it cannot be closed yet")
            if not comment.strip():
                raise ValueError("A closure comment is required")
        db.x("UPDATE alerts SET state=? WHERE alert_id=?", (to, aid))
        self._event(aid, user, action, comment)
        self.version += 1
        return to

    def comment(self, aid, user, comment):
        self._event(aid, user, "comment", comment)
        self.version += 1


ENGINE = Engine()
