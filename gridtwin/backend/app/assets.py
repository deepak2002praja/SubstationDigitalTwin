"""Asset register built from the 3D twin's component list.

Each asset_id is the immutable id bound to the twin's GLB nodes (never a display name).
Ratings are generic demo values, clearly labelled; they are not nameplate data.
"""
import json
from pathlib import Path

from .catalogue import CATALOGUE, DGA_GASES

ROOT = Path(__file__).resolve().parents[2]
TWIN_DATA = ROOT / "twin" / "twin-data.json"

SITE = {"site_id": "SITE-01", "name": "Reference 220/132 kV switchyard (generic demo)",
        "note": "Generic one-yard model. Ratings, limits and telemetry are SIMULATED and not approved by a qualified electrical team."}

KIND_TO_CLASS = {"transformer": "TR", "breaker": "CB", "gis": "GIS", "isolator": "DS", "ct": "CT",
                 "arrester": "LA", "bus": "BUS", "battery": "BAT", "building": "BLDG",
                 "tower": "STRUCT", "gantry": "STRUCT", "post": "STRUCT"}
PANEL_CLASS = {"CHG": "CHG", "DCDB": "DCBUS"}

CLASS_NAME = {"TR": "Power transformer", "CB": "SF6 circuit breaker", "GIS": "220 kV GIS (SF6)", "DS": "Disconnector",
              "CT": "Instrument transformers / bay metering", "LA": "Surge arrester", "BUS": "Busbar",
              "BAT": "Station battery", "BLDG": "Control building", "STRUCT": "Steel structure", "CHG": "Battery charger",
              "DCBUS": "DC distribution board", "PANEL": "Panel / switchboard", "WS": "Yard weather station", "GW": "IoT gateway"}

# Disconnectors fitted with an earth switch (others report P018 as not applicable).
EARTH_SWITCH = {"L1-89L", "L2-89L", "A-89T", "B-89T", "C-89", "D-89", "F1-89S"}

RATINGS = {
    "T1": {"rated_mva": 160, "voltage": "220/132 kV", "cooling": "ONAN/ONAF", "oltc": "±8 × 1.25 %"},
    "T2": {"rated_mva": 40, "voltage": "132/33 kV", "cooling": "ONAN/ONAF", "oltc": "±8 × 1.25 %"},
    "T3": {"rated_mva": 20, "voltage": "33/11 kV", "cooling": "ONAN"},
    "T4": {"rated_mva": 20, "voltage": "33/11 kV", "cooling": "ONAN"},
}


def _bay(cid: str, kind: str) -> str:
    if cid in ("T1", "T2", "T3", "T4"):
        return cid
    if cid.startswith("BUS") or cid in ("BGAN",):
        return "BUS"
    if "-" in cid:
        p = cid.split("-")[0]
        return p if p in ("L1", "L2", "A", "B", "C", "D", "F1", "F2", "F3", "G33") else "SS"
    if cid in ("GIS", "TWR"):
        return "L"
    return "SS"


BAY_NAME = {"L1": "220 kV line bay L1", "L2": "220 kV line bay L2", "L": "220 kV line / GIS", "T1": "Transformer T1",
            "T2": "Transformer T2", "T3": "Transformer T3", "T4": "Transformer T4", "A": "132 kV bay A", "B": "132 kV bay B",
            "C": "132 kV bay C", "D": "132 kV bay D", "F1": "Feeder F1", "F2": "Feeder F2", "F3": "Feeder F3",
            "BUS": "132 kV double bus", "G33": "33 kV GIS", "SS": "Station services", "YARD": "Yard / site"}


def _rating(cid, cls, lvl):
    if cid in RATINGS:
        return RATINGS[cid]
    kv = {"220": 220, "132": 132, "33": 33}.get(str(lvl))
    if cls in ("CB", "GIS"):
        return {"voltage": f"{kv} kV", "rated_current_a": 3150 if kv == 220 else 2000, "breaking_ka": 40, "medium": "SF6"}
    if cls == "DS":
        return {"voltage": f"{kv} kV", "rated_current_a": 2000}
    if cls == "CT":
        return {"voltage": f"{kv} kV", "ratio": "2000/1 A" if kv == 220 else "1200/1 A"}
    if cls == "BUS":
        return {"voltage": "132 kV", "rated_current_a": 3150}
    if cls == "BAT":
        return {"voltage": "220 V DC", "capacity_ah": 400}
    if cls == "LA":
        return {"voltage": f"{kv} kV"}
    return {}


def applicable_params(asset):
    cls = asset["class"]
    out = []
    for p in CATALOGUE.values():
        if cls not in p["asset_classes"]:
            continue
        if p["parameter_id"] == "P018" and asset["asset_id"] not in EARTH_SWITCH:
            continue
        if p["parameter_id"] in ("P024", "P025", "P052", "P054", "P056") and asset["asset_id"] not in ("T1", "T2"):
            continue  # small ONAN units: no Buchholz/PRD/DGA/fan-group/OLTC instrumentation modelled
        out.append(p["parameter_id"])
    return out


def tag_components(asset_id, param_id):
    return DGA_GASES if param_id == "P052" else [""]


def load_assets():
    d = json.loads(TWIN_DATA.read_text(encoding="utf-8"))
    assets = {}
    for c in d["components"]:
        cid = c["id"]
        cls = PANEL_CLASS.get(cid) or KIND_TO_CLASS.get(c["kind"], "PANEL")
        a = {"asset_id": cid, "name": c["label"], "class": cls, "class_name": CLASS_NAME.get(cls, cls),
             "twin_kind": c["kind"], "voltage_level": str(c.get("lvl", "")), "bay_id": _bay(cid, c["kind"]),
             "site_id": SITE["site_id"], "model_node": cid, "serial_model": "Generic model (demo)",
             "ratings": _rating(cid, cls, c.get("lvl")), "ratings_note": "Generic demo ratings, not nameplate data",
             "commissioning_date": None, "function": c.get("fn", ""), "parent": None, "switchable": bool(c.get("sw"))}
        assets[cid] = a
    for extra in ({"asset_id": "WS-01", "name": "Yard weather station", "class": "WS", "bay_id": "YARD"},
                  {"asset_id": "GW-01", "name": "IoT edge gateway", "class": "GW", "bay_id": "SS"}):
        extra.update({"class_name": CLASS_NAME[extra["class"]], "twin_kind": None, "voltage_level": "LV",
                      "site_id": SITE["site_id"], "model_node": None, "serial_model": "Generic model (demo)", "ratings": {},
                      "ratings_note": "", "commissioning_date": None, "function": "", "parent": None, "switchable": False})
        assets[extra["asset_id"]] = extra
    for a in assets.values():
        a["bay_name"] = BAY_NAME.get(a["bay_id"], a["bay_id"])
        a["parameters"] = applicable_params(a)
    return assets


ASSETS = load_assets()
