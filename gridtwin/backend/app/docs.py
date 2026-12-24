"""Permissions-filtered document store with versioned, section-level chunks.

Retrieval is restricted to released (approved, or labelled demo) current revisions, to the
selected asset class and to the user's role. Lexical BM25 scoring keeps the demo dependency
free; swap `search()` for pgvector/Qdrant embeddings in the pilot without changing callers.
"""
import datetime as dt
import math
import re
from pathlib import Path

DOC_DIR = Path(__file__).resolve().parents[1] / "docs"
RELEASED = {"approved", "demo"}
_WORD = re.compile(r"[a-z0-9]+")


def _tok(s):
    return _WORD.findall(s.lower())


def _parse(path: Path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    body = m.group(2)
    meta["revision"] = int(meta["revision"])
    meta["asset_classes"] = [c.strip() for c in meta["asset_classes"].split(",")]
    meta["access_scope"] = [c.strip() for c in meta["access_scope"].split(",")]
    meta["file"] = path.name
    chunks = []
    preamble, *secs = re.split(r"\n(?=## )", "\n" + body)
    meta["notice"] = preamble.strip()
    for s in secs:
        head, _, content = s.strip().partition("\n")
        chunks.append({"section": head.lstrip("# ").strip(), "text": content.strip()})
    meta["chunks"] = chunks
    return meta


def load():
    docs = [_parse(p) for p in sorted(DOC_DIR.glob("*.md"))]
    today = dt.date.today().isoformat()
    current = {}
    for d in docs:
        if d["approval_state"] in RELEASED and d["effective_date"] <= today:
            if d["doc_id"] not in current or d["revision"] > current[d["doc_id"]]["revision"]:
                current[d["doc_id"]] = d
    for d in docs:
        d["is_current"] = current.get(d["doc_id"]) is d
    return docs


def catalog(role):
    return [{k: d[k] for k in ("doc_id", "title", "revision", "effective_date", "approval_state", "asset_classes", "is_current", "notice")}
            | {"sections": [c["section"] for c in d["chunks"]], "accessible": role in d["access_scope"]} for d in load()]


def search(query, role, asset_class=None, k=4):
    """Returns (hits, excluded_reasons). Only released, current, role-permitted, class-applicable chunks."""
    docs = load()
    excluded = []
    pool = []
    for d in docs:
        if role not in d["access_scope"]:
            excluded.append(f"{d['doc_id']} r{d['revision']}: not permitted for role {role}")
            continue
        if not d["is_current"]:
            excluded.append(f"{d['doc_id']} r{d['revision']}: {d['approval_state']} / not the current released revision")
            continue
        if asset_class and asset_class not in d["asset_classes"]:
            continue
        for c in d["chunks"]:
            pool.append((d, c))
    if not pool:
        return [], excluded
    qt = set(_tok(query))
    N = len(pool)
    dfreq = {t: sum(1 for _, c in pool if t in set(_tok(c["section"] + " " + c["text"]))) for t in qt}
    avg = sum(len(_tok(c["text"])) for _, c in pool) / N
    scored = []
    for d, c in pool:
        toks = _tok(c["section"] + " " + c["text"] + " " + d["title"])
        tf = {t: toks.count(t) for t in qt}
        s = 0.0
        for t in qt:
            if tf[t]:
                idf = math.log(1 + (N - dfreq[t] + 0.5) / (dfreq[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(toks) / avg))
        if s > 0:
            scored.append((s, d, c))
    scored.sort(key=lambda r: -r[0])
    hits = [{"doc_id": d["doc_id"], "title": d["title"], "revision": d["revision"], "effective_date": d["effective_date"],
             "approval_state": d["approval_state"], "section": c["section"], "excerpt": c["text"], "notice": d["notice"],
             "score": round(s, 3)} for s, d, c in scored[:k]]
    return hits, excluded
