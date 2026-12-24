"""Ingestion pipeline and latest-value store.

Adapters (today only the simulator) hand samples to `ingest()`. The pipeline validates,
normalises units, de-duplicates by (tag, seq), keeps out-of-order samples in history without
letting them overwrite newer values, and preserves quality. Missing readings are never turned
into zero or "normal": a tag with no fresh sample is reported STALE.
"""
import time
import threading

from . import db
from .assets import ASSETS
from .catalogue import CATALOGUE

QUALITIES = {"GOOD", "UNCERTAIN", "INVALID", "STALE"}
HEARTBEAT_S = 60  # state/event tags are re-confirmed by an integrity poll


def tag_id(asset_id, param_id, comp=""):
    return f"{asset_id}.{param_id}" + (f".{comp}" if comp else "")


class Store:
    def __init__(self):
        self.latest: dict[str, dict] = {}
        self.last_seq: dict[str, int] = {}
        self.seen: dict[str, set] = {}
        self.last_persist: dict[str, float] = {}
        self.pending: list[tuple] = []
        self.lock = threading.RLock()
        self.stats = {"received": 0, "duplicates": 0, "out_of_order": 0, "rejected": 0}

    # ---- ingestion -------------------------------------------------------
    def ingest(self, s: dict) -> bool:
        """s: tag_id, asset_id, parameter_id, component, value, unit, quality, observed_at, seq, source, simulated."""
        p = CATALOGUE.get(s["parameter_id"])
        if p is None or s["asset_id"] not in ASSETS or s.get("quality") not in QUALITIES:
            self.stats["rejected"] += 1
            return False
        if p["data_type"] == "state" and s["value"] not in p["states"]:
            self.stats["rejected"] += 1
            return False
        s["received_at"] = time.time()
        s.setdefault("unit", p["unit"])
        tid = s["tag_id"]
        with self.lock:
            seen = self.seen.setdefault(tid, set())
            if s["seq"] in seen:
                self.stats["duplicates"] += 1
                return False
            seen.add(s["seq"])
            if len(seen) > 200:
                for old in sorted(seen)[:100]:
                    seen.discard(old)
            self.stats["received"] += 1
            cur = self.latest.get(tid)
            changed = cur is None or cur["value"] != s["value"] or cur["quality"] != s["quality"]
            if cur is not None and s["observed_at"] < cur["observed_at"]:
                self.stats["out_of_order"] += 1  # keep in history, do not regress the latest value
            else:
                self.latest[tid] = s
                self.last_seq[tid] = max(s["seq"], self.last_seq.get(tid, -1))
            # history: analog every 10 s (or own cadence), states on change + heartbeat
            interval = 10 if p["data_type"] == "number" else HEARTBEAT_S
            state_change = changed and p["data_type"] == "state"
            if state_change or s["quality"] != (cur or {}).get("quality") or \
                    s["observed_at"] - self.last_persist.get(tid, 0) >= max(interval, p["cadence_s"]):
                self.last_persist[tid] = s["observed_at"]
                num = s["value"] if isinstance(s["value"], (int, float)) else None
                txt = None if num is not None else str(s["value"])
                self.pending.append((tid, s["asset_id"], s["parameter_id"], s.get("component", ""), s["observed_at"],
                                     s["received_at"], num, txt, s["unit"], s["quality"], s.get("source", ""),
                                     s["seq"], 1 if s.get("simulated", True) else 0))
        return True

    def flush(self):
        with self.lock:
            rows, self.pending = self.pending, []
        if rows:
            db.many("INSERT OR IGNORE INTO samples VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)

    def prune(self, keep_s=6 * 3600):
        db.x("DELETE FROM samples WHERE observed_at < ?", (time.time() - keep_s,))

    # ---- reading ---------------------------------------------------------
    def stale_after(self, param_id):
        p = CATALOGUE[param_id]
        if p["data_type"] == "state":
            return HEARTBEAT_S * 3
        return max(3 * p["cadence_s"], 20)

    def view(self, s: dict, now=None) -> dict:
        now = now or time.time()
        age = now - s["observed_at"]
        stale = age > self.stale_after(s["parameter_id"])
        q = "STALE" if stale else s["quality"]
        return {"tag_id": s["tag_id"], "asset_id": s["asset_id"], "parameter_id": s["parameter_id"],
                "component": s.get("component", ""), "value": s["value"], "unit": s["unit"], "quality": q,
                "source_quality": s["quality"], "observed_at": s["observed_at"], "received_at": s["received_at"],
                "age_s": round(age, 1), "source": s.get("source", ""), "simulated": s.get("simulated", True)}

    def for_asset(self, asset_id):
        now = time.time()
        with self.lock:
            return [self.view(s, now) for s in self.latest.values() if s["asset_id"] == asset_id]

    def get(self, asset_id, param_id, comp=""):
        s = self.latest.get(tag_id(asset_id, param_id, comp))
        return self.view(s) if s else None

    def value(self, asset_id, param_id, comp=""):
        """Value only when fresh and GOOD/UNCERTAIN, else None (never a fake 0)."""
        v = self.get(asset_id, param_id, comp)
        if not v or v["quality"] in ("STALE", "INVALID"):
            return None
        return v["value"]

    def all_views(self):
        now = time.time()
        with self.lock:
            return [self.view(s, now) for s in self.latest.values()]


STORE = Store()
