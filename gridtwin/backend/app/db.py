"""SQLite storage for samples, alerts, audit and work records.

SQLite keeps the demo self-contained. The schema maps 1:1 onto the spec's PostgreSQL +
TimescaleDB layout (samples -> hypertable) for the pilot deployment.
"""
import json
import sqlite3
import threading
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "gridtwin.db"
_lock = threading.RLock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS samples(
  tag_id TEXT, asset_id TEXT, parameter_id TEXT, component TEXT,
  observed_at REAL, received_at REAL, value_num REAL, value_text TEXT,
  unit TEXT, quality TEXT, source TEXT, seq INTEGER, simulated INTEGER);
CREATE INDEX IF NOT EXISTS ix_samples ON samples(asset_id, parameter_id, observed_at);
CREATE UNIQUE INDEX IF NOT EXISTS ux_samples ON samples(tag_id, seq);
CREATE TABLE IF NOT EXISTS alerts(
  alert_id INTEGER PRIMARY KEY AUTOINCREMENT, tag_id TEXT, asset_id TEXT, parameter_id TEXT,
  rule_id TEXT, rule_version TEXT, severity TEXT, category TEXT, title TEXT, detail TEXT,
  state TEXT, active INTEGER, stale INTEGER DEFAULT 0, raised_at REAL, last_seen REAL, cleared_at REAL,
  count INTEGER DEFAULT 1, correlation_id INTEGER, evidence TEXT, work_id INTEGER, simulated INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS alert_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id INTEGER, at REAL, actor TEXT, action TEXT, comment TEXT);
CREATE TABLE IF NOT EXISTS audit(
  id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL, actor TEXT, role TEXT, action TEXT, target TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS work(
  work_id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id TEXT, title TEXT, severity TEXT, summary TEXT,
  evidence TEXT, docs TEXT, inspection TEXT, state TEXT, created_by TEXT, created_at REAL,
  reviewer TEXT, decided_at REAL, decision_comment TEXT, alert_id INTEGER, diagnostic_id TEXT);
CREATE TABLE IF NOT EXISTS reviews(
  diagnostic_key TEXT PRIMARY KEY, status TEXT, reviewer TEXT, at REAL, comment TEXT, failure_label TEXT);
CREATE TABLE IF NOT EXISTS users(
  user_id TEXT PRIMARY KEY, name TEXT, role TEXT, created_at REAL, created_by TEXT);
CREATE TABLE IF NOT EXISTS limits(
  tag_id TEXT PRIMARY KEY, asset_id TEXT, parameter_id TEXT, component TEXT,
  min REAL, max REAL, set_by TEXT, set_at REAL, comment TEXT);
CREATE TABLE IF NOT EXISTS copilot_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL, actor TEXT, asset_id TEXT, question TEXT, answer TEXT,
  model TEXT, sources TEXT, tools TEXT, usage TEXT);
"""


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False, isolation_level=None)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.executescript(SCHEMA)
    return _conn


def q(sql, args=()):
    with _lock:
        return [dict(r) for r in conn().execute(sql, args).fetchall()]


def x(sql, args=()):
    with _lock:
        cur = conn().execute(sql, args)
        return cur.lastrowid


def many(sql, rows):
    with _lock:
        c = conn()
        c.execute("BEGIN")
        c.executemany(sql, rows)
        c.execute("COMMIT")


def audit(actor, role, action, target="", detail=None):
    import time
    x("INSERT INTO audit(at,actor,role,action,target,detail) VALUES(?,?,?,?,?,?)",
      (time.time(), actor, role, action, target, json.dumps(detail) if detail is not None else None))
