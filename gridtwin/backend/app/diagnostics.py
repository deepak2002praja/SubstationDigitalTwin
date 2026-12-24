"""Rule-based failure hypotheses (spec section 11, stage A rules/trends).

Every result follows the diagnostic result contract: asset, time, suspected failure modes,
supporting and contradicting readings, trend window, data-quality status, missing evidence,
rule version, confidence/uncertainty, source tags and reviewer status. Results are always
"suspected" until a qualified engineer records a confirmation. No automatic field action.
"""
import statistics
import time

from . import db
from .assets import ASSETS
from .catalogue import CATALOGUE
from .telemetry import STORE

RULE_VERSION = "diag-rules-demo-v1"


def history(asset_id, param_id, minutes=10, comp=""):
    t0 = time.time() - minutes * 60
    return db.q("SELECT observed_at t, value_num v, value_text s, quality q FROM samples WHERE asset_id=? AND parameter_id=? "
                "AND component=? AND observed_at>=? ORDER BY observed_at", (asset_id, param_id, comp, t0))


def slope_per_min(rows):
    pts = [(r["t"], r["v"]) for r in rows if r["v"] is not None and r["q"] in ("GOOD", "UNCERTAIN")]
    if len(pts) < 4:
        return None
    mt = statistics.fmean(t for t, _ in pts)
    mv = statistics.fmean(v for _, v in pts)
    den = sum((t - mt) ** 2 for t, _ in pts)
    return None if den == 0 else sum((t - mt) * (v - mv) for t, v in pts) / den * 60


def ev(asset, pid, text, comp=""):
    v = STORE.get(asset, pid, comp)
    return {"tag_id": f"{asset}.{pid}" + (f".{comp}" if comp else ""), "parameter": CATALOGUE[pid]["name"], "text": text,
            "value": v["value"] if v else None, "unit": CATALOGUE[pid]["unit"], "quality": v["quality"] if v else "NO DATA",
            "observed_at": v["observed_at"] if v else None}


def missing(pid, why):
    return {"parameter_id": pid, "parameter": CATALOGUE[pid]["name"], "why": why,
            "status": "not configured" if not CATALOGUE[pid]["configured"] else "unavailable"}


def _confidence(sup, con, dq_ok):
    if not dq_ok:
        return "low (data quality issue)"
    score = len(sup) - len(con)
    return "medium" if score >= 2 else "low"


def _result(key, asset, title, modes, sup, con, miss, window, dq_ok, output, alts):
    r = db.q("SELECT * FROM reviews WHERE diagnostic_key=?", (key,))
    rev = r[0] if r else {"status": "unreviewed", "reviewer": None, "at": None, "comment": None, "failure_label": None}
    return {"key": key, "asset_id": asset, "asset_name": ASSETS[asset]["name"], "title": title, "status": "suspected",
            "failure_modes": modes, "alternatives": alts, "supporting": sup, "contradicting": con, "missing_evidence": miss,
            "trend_window_min": window, "data_quality": "ok" if dq_ok else "degraded", "rule_version": RULE_VERSION,
            "confidence": _confidence(sup, con, dq_ok), "output_to_maintenance": output, "at": time.time(),
            "review": rev, "simulated": True}


def tr_thermal(t):
    oil, k, amb, fan = (STORE.get(t, "P021"), STORE.value(t, "P036"), STORE.value("WS-01", "P066"), STORE.value(t, "P054"))
    if not oil or oil["quality"] == "STALE" or k is None:
        return None
    k /= 100
    amb_used = amb if amb is not None else 26.0
    expected = amb_used + 52 * ((1 + 5 * k * k) / 6) ** 0.8 * (0.78 if fan == "on" else 1.0)
    resid = oil["value"] - expected
    if resid < 6 and fan != "fault":
        return None
    sl = slope_per_min(history(t, "P021", 10))
    sup, con = [], []
    sup.append(ev(t, "P021", f"Top-oil {oil['value']:.1f} °C is {resid:+.1f} °C above the load/ambient expectation ({expected:.1f} °C)"))
    if fan == "fault":
        sup.append(ev(t, "P054", "Cooling fan group feedback reports FAULT"))
    elif fan == "on":
        con.append(ev(t, "P054", "Fan group feedback reports running"))
    if sl is not None and sl > 0.2:
        sup.append(ev(t, "P021", f"Oil temperature rising {sl:.2f} °C/min over 10 min"))
    if k >= 0.9:
        con.append(ev(t, "P036", f"Loading {k*100:.0f} % is high and explains part of the heating"))
    else:
        sup.append(ev(t, "P036", f"Loading {k*100:.0f} % does not explain the temperature on its own"))
    wnd = STORE.value(t, "P022")
    if wnd is not None:
        sup.append(ev(t, "P022", f"Winding temperature {wnd:.1f} °C follows the oil rise"))
    if amb is None:
        con.append({"text": "Ambient temperature unavailable; a fixed 26 °C was assumed", "quality": "NO DATA"})
    miss = [missing("P055", "oil pump feedback would separate pump and fan faults"),
            missing("P051", "vibration could show a seized fan motor"),
            {"parameter": "Redundant OTI", "why": "no second sensor to confirm measurement validity", "status": "not installed"}]
    return _result(f"TR-THERMAL:{t}", t, f"{t}: abnormal heating / reduced cooling suspected",
                   ["Cooling system failure (fans)", "Abnormal internal heating"],
                   sup, con, miss, 10, oil["quality"] == "GOOD",
                   "Thermal anomaly. Check cooling feedback and measurement validity through approved review.",
                   ["Oil temperature sensor drift", "High ambient / solar gain", "Internal fault (see DGA)"])


def cb_gas(cb):
    d = STORE.get(cb, "P019")
    if not d or d["quality"] == "STALE":
        return None
    sl = slope_per_min(history(cb, "P019", 10))
    if d["value"] > 34.5 and (sl is None or sl > -0.1):
        return None
    sup = [ev(cb, "P019", f"SF6 density {d['value']:.2f} kg/m³ (nominal 36.0)")]
    if sl is not None and sl < -0.1:
        sup.append(ev(cb, "P019", f"Density falling {sl:.2f} kg/m³/min over 10 min"))
    lr = STORE.value(cb, "P046")
    if lr is not None and lr > 0.5:
        sup.append(ev(cb, "P046", f"Estimated leakage rate {lr:.1f} %/year (above 0.5 %/year)"))
    if STORE.value(cb, "P020") == "active":
        sup.append(ev(cb, "P020", "Low-density lockout is ACTIVE"))
    peers = [STORE.value(o, "P019") for o, a in ASSETS.items() if a["class"] in ("CB", "GIS") and o != cb]
    peers = [p for p in peers if p is not None]
    con = []
    if peers and statistics.fmean(peers) < 34.5:
        con.append({"text": "Other breakers also read low: common cause (temperature compensation / monitor) possible"})
    else:
        sup.append({"text": f"Other {len(peers)} breakers stable around {statistics.fmean(peers):.1f} kg/m³ — points to this breaker"})
    miss = [missing("P064", "mechanism pressure not instrumented"),
            {"parameter": "Density monitor calibration record", "why": "rules out a monitor fault", "status": "not connected"}]
    return _result(f"CB-GAS:{cb}", cb, f"{cb}: SF6 gas leak or density monitor issue suspected",
                   ["SF6 leak (seal/flange)", "Density monitor fault"], sup, con, miss, 10, d["quality"] == "GOOD",
                   "Possible gas leak or monitor issue; prioritise approved inspection.", ["Monitor drift", "Temperature compensation error"])


def hotspot(ds):
    v, amb = STORE.value(ds, "P049"), STORE.value("WS-01", "P066")
    if v is None or amb is None:
        return None
    peers = [STORE.value(o, "P049") for o, a in ASSETS.items() if a["class"] == "DS" and o != ds]
    peers = [p - amb for p in peers if p is not None]
    if not peers:
        return None
    med = statistics.median(peers)
    if (v - amb) - med < 15:
        return None
    bay = ASSETS[ds]["bay_id"]
    sup = [ev(ds, "P049", f"Contact {v:.1f} °C = {v-amb:.1f} °C above ambient vs median {med:.1f} °C for other isolators")]
    cur = STORE.value(f"{bay}-CT2", "P004") or STORE.value(f"{bay}-CT1", "P004")
    con = []
    if cur is not None:
        (sup if cur < 1500 else con).append({"text": f"Bay current {cur:.0f} A {'is well below rating' if cur < 1500 else 'is near rating'}"})
    miss = [{"parameter": "Phase-resolved thermal", "why": "only one sensor per isolator in the demo", "status": "not installed"},
            {"parameter": "IR thermography survey", "why": "confirms the hot component", "status": "not connected"}]
    return _result(f"HOTSPOT:{ds}", ds, f"{ds}: contact or connection degradation suspected", ["Contact resistance increase", "Loose connection"],
                   sup, con, miss, 10, True, "Possible contact or connection degradation; qualified review.", ["Sensor mounting fault", "Solar heating"])


def dc_supply():
    v = STORE.get("DCDB", "P026")
    if not v or v["quality"] == "STALE" or v["value"] >= 222:
        return None
    sl = slope_per_min(history("DCDB", "P026", 10))
    sup = [ev("DCDB", "P026", f"DC control supply {v['value']:.1f} V (float ~232 V)")]
    if sl is not None and sl < -0.2:
        sup.append(ev("DCDB", "P026", f"Falling {sl:.2f} V/min — battery discharging"))
    miss = [missing("P063", "charger status would confirm a charger fault"), missing("P060", "state of charge"),
            missing("P065", "DC earth leakage")]
    return _result("DC:DCDB", "DCDB", "DC supply: charger or DC system degradation suspected", ["Charger failure", "AC supply loss to charger"],
                   sup, [], miss, 10, v["quality"] == "GOOD", "Possible loss of DC reliability; escalate per site policy.",
                   ["DC earth fault", "Transducer fault"])


def comms():
    out = []
    stale = [v for v in STORE.all_views() if v["quality"] == "STALE"]
    gw = STORE.get("GW-01", "P087")
    if gw and gw["value"] == "offline":
        iot = [v for v in stale if v["asset_id"] == "WS-01"]
        sup = [ev("GW-01", "P087", "Gateway heartbeat reports OFFLINE"), {"text": f"{len(iot)} environmental tags stale"}]
        con = [{"text": "Substation equipment tags (CT/CB/TR) remain fresh: this is not an equipment fault"}]
        out.append(_result("COMMS:GW-01", "GW-01", "IoT gateway communication failure (instrumentation, not an asset fault)",
                           ["Gateway/network failure"], sup, con, [missing("P090", "link latency"), missing("P089", "signal strength")],
                           5, True, "Separate the instrumentation/network problem from asset faults.", ["Power loss at gateway"]))
    by_asset = {}
    for v in stale:
        if v["asset_id"] != "WS-01":
            by_asset.setdefault(v["asset_id"], []).append(v)
    for a, vs in by_asset.items():
        fresh = [v for v in STORE.for_asset(a) if v["quality"] != "STALE"]
        sup = [{"tag_id": v["tag_id"], "parameter": CATALOGUE[v["parameter_id"]]["name"], "text": f"No update for {v['age_s']:.0f} s",
                "quality": "STALE", "value": v["value"], "observed_at": v["observed_at"]} for v in vs]
        con = [{"text": f"{len(fresh)} other tags on {a} are still updating: not a full communication loss"}] if fresh else []
        out.append(_result(f"SENSOR:{a}", a, f"{a}: sensor or channel failure ({len(vs)} tag{'s' if len(vs) > 1 else ''} stale)",
                           ["Sensor failure", "Transducer/IED channel fault"], sup, con, [], 5, False,
                           "Instrumentation problem; the asset condition behind these tags is UNKNOWN until data returns.",
                           ["Wiring fault", "Adapter mapping error"]))
    return out


def protection():
    out = []
    for cb, a in ASSETS.items():
        if a["class"] not in ("CB", "GIS") or STORE.value(cb, "P016") != "trip":
            continue
        sup = [ev(cb, "P016", "Breaker trip status: TRIP"), ev(cb, "P014", f"Breaker position: {STORE.value(cb, 'P014')}")]
        for p in ("P008", "P009"):
            if STORE.value(cb, p) == "active":
                sup.append(ev(cb, p, f"{CATALOGUE[p]['name']} indication ACTIVE"))
        bay = a["bay_id"]
        i = STORE.value(f"{bay}-CT", "P004")
        if i is not None:
            sup.append(ev(f"{bay}-CT", "P004", f"Bay current now {i:.0f} A"))
        miss = [{"parameter": "Disturbance record / fault locator", "why": "fault type and distance", "status": "not connected"}]
        out.append(_result(f"PROT:{cb}", cb, f"{cb}: protection operated on a bay fault", ["Line/feeder earth fault", "Overcurrent"],
                           sup, [], miss, 5, True, "Protection operated. Fault investigation by the protection engineer; "
                           "re-energisation only under the site's switching procedure (outside this platform).", ["Spurious trip (relay/wiring)"]))
    return out


def run_all():
    res = []
    for t in ("T1", "T2"):
        r = tr_thermal(t)
        r and res.append(r)
    for cb, a in ASSETS.items():
        if a["class"] in ("CB", "GIS"):
            r = cb_gas(cb)
            r and res.append(r)
        if a["class"] == "DS":
            r = hotspot(cb)
            r and res.append(r)
    r = dc_supply()
    r and res.append(r)
    res += comms() + protection()
    return res


def review(key, user, status, comment, failure_label=None):
    if status not in ("confirmed", "rejected", "needs more evidence"):
        raise ValueError("status must be confirmed, rejected or needs more evidence")
    db.x("INSERT OR REPLACE INTO reviews VALUES(?,?,?,?,?,?)", (key, status, user, time.time(), comment, failure_label))
