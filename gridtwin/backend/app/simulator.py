"""Simulated telemetry adapter (every sample carries simulated=true).

Generates the 40 MVP parameter types plus the 4 optional IoT demo types for every applicable
asset, from a simple load-flow and thermal model, and replays scripted scenarios used by the
acceptance tests (trip, cooling failure, SF6 leak, sensor/gateway loss, DC charger fault,
isolator hotspot). This is a demo signal generator, not an engineering simulation.
"""
import math
import random
import time
from datetime import datetime

from .assets import ASSETS, tag_components
from .catalogue import CATALOGUE
from .telemetry import STORE, tag_id

SQRT3 = math.sqrt(3)
TICK_S = 2.0

SCENARIOS = {
    "tr_cooling": {"name": "T1 cooling fan group failure", "asset": "T1",
                   "detail": "Fan group feedback goes to fault; station demand held at 76 %. Oil and winding temperatures rise."},
    "sf6_leak": {"name": "L1 breaker SF6 leak", "asset": "L1-CB",
                 "detail": "SF6 density of L1-CB falls steadily: warning, then low-density lockout."},
    "cb_trip": {"name": "Feeder F1 earth fault and trip", "asset": "F1-CB",
                "detail": "Earth-fault protection operates; F1-CB trips open; feeder current falls to zero."},
    "sensor_offline": {"name": "T1 oil temperature sensor offline", "asset": "T1",
                       "detail": "The T1 top-oil temperature tag stops updating; it must show STALE, never normal."},
    "gateway_offline": {"name": "IoT gateway offline", "asset": "GW-01",
                        "detail": "Gateway heartbeat lost: environmental tags go stale; asset data unaffected."},
    "dc_charger": {"name": "DC charger fault", "asset": "DCDB",
                   "detail": "Charger output lost; DC control supply falls to battery voltage and keeps dropping."},
    "isolator_hotspot": {"name": "Bay A isolator contact hotspot", "asset": "A-89S",
                         "detail": "Contact temperature of A-89S rises well above the other phases/bays at the same current."},
}


def day_curve(t: float) -> float:
    """Station demand factor 0.45..0.83 over the local day (peak below the 85 % trip line)."""
    h = datetime.fromtimestamp(t).hour + datetime.fromtimestamp(t).minute / 60
    m = 0.52 + 0.20 * math.exp(-((h - 10.5) / 3.2) ** 2) + 0.31 * math.exp(-((h - 19.5) / 2.6) ** 2)
    return max(0.45, min(0.83, m))


class Simulator:
    def __init__(self):
        r = random.Random(7)
        self.rng = random.Random()
        self.seq: dict[str, int] = {}
        self.active: dict[str, float] = {}  # scenario -> start time
        self.cb = {a: "closed" for a, x in ASSETS.items() if x["class"] in ("CB", "GIS")}
        self.cb_ops = {a: r.randint(180, 900) for a in self.cb}
        self.sf6 = {a: 36.0 + r.uniform(-0.3, 0.3) for a in self.cb}
        self.oil = {"T1": 52.0, "T2": 48.0, "T3": 41.0, "T4": 41.0}
        self.fans = {"T1": "off", "T2": "off"}
        self.freq = 50.0
        self.dcv = 232.0
        self.hot = 0.0
        self.dga = {"T1": [38, 18, 0.4, 9, 14, 290, 2400], "T2": [31, 12, 0.2, 6, 10, 240, 2100]}
        self.amb = 26.0

    # ---- scenario control (simulation only, never a field command) ----------
    def start(self, name):
        if name not in SCENARIOS:
            raise KeyError(name)
        self.active[name] = time.time()
        if name == "cb_trip":
            self.cb["F1-CB"] = "open"
            self.cb_ops["F1-CB"] += 1
        if name == "sf6_leak":
            self.cb["L1-CB"] = self.cb["L1-CB"]

    def stop(self, name):
        self.active.pop(name, None)
        if name == "cb_trip":
            self.cb["F1-CB"] = "closed"
            self.cb_ops["F1-CB"] += 1
        if name == "sf6_leak":
            self.sf6["L1-CB"] = 36.0
        if name == "isolator_hotspot":
            self.hot = 0.0

    def reset(self):
        for n in list(self.active):
            self.stop(n)

    def breaker_states(self):
        return dict(self.cb)

    # ---- emission -----------------------------------------------------------
    def emit(self, asset, param, value, comp="", quality="GOOD", now=None):
        tid = tag_id(asset, param, comp)
        self.seq[tid] = self.seq.get(tid, 0) + 1
        if isinstance(value, float):
            value = round(value, 3)
        STORE.ingest({"tag_id": tid, "asset_id": asset, "parameter_id": param, "component": comp, "value": value,
                      "unit": CATALOGUE[param]["unit"], "quality": quality, "observed_at": now or time.time(),
                      "seq": self.seq[tid], "source": "SIM adapter (" + CATALOGUE[param]["source_type"] + ")",
                      "simulated": True})

    def n(self, s):
        return self.rng.gauss(0, s)

    def step(self):
        now = time.time()
        A = self.active
        x = 0.76 if "tr_cooling" in A else day_curve(now)
        hour = datetime.fromtimestamp(now).hour + datetime.fromtimestamp(now).minute / 60
        self.amb = 24 + 6 * math.sin((hour - 9) / 24 * 2 * math.pi) + self.n(0.05)
        self.freq += (50.0 - self.freq) * 0.1 + self.n(0.004)

        # --- power flow (MW) ---
        f_share = {"F1": 0.40, "F2": 0.30, "F3": 0.30}
        feeders = {f: (0 if f == "F1" and self.cb.get("F1-CB") == "open" else 150 * x * s) for f, s in f_share.items()}
        p_t2 = 25 * x
        p_t1 = (sum(feeders.values()) + p_t2) * 1.004
        p_in = p_t1 * 1.002
        pf = 0.95
        meter = {"L1-CT": (220, p_in / 2), "L2-CT": (220, p_in / 2), "A-CT1": (132, p_t1 / 2), "A-CT2": (132, p_t1 / 2),
                 "B-CT1": (132, p_t1 / 2), "B-CT2": (132, p_t1 / 2), "C-CT2": (132, p_t2 / 2), "D-CT2": (132, p_t2 / 2),
                 "F1-CT": (132, feeders["F1"])}
        bay_amps = {}
        for ct, (kv, p) in meter.items():
            v_ll = kv * (1.0 + self.n(0.002)) * (0.99 if kv == 132 else 1.0)
            i = p * 1000 / (SQRT3 * v_ll * pf) if p > 0 else 0.0
            bay_amps[ct.split("-")[0]] = i
            for k, ph in enumerate(("P001", "P002", "P003")):
                self.emit(ct, ph, v_ll / SQRT3 * (1 + self.n(0.0015)), now=now)
            for k, ph in enumerate(("P004", "P005", "P006")):
                self.emit(ct, ph, max(0.0, i * (1 + (0.01 * (k - 1)) + self.n(0.004))) if i else 0.0, now=now)
            self.emit(ct, "P007", self.freq, now=now)
            self.emit(ct, "P031", p, now=now)
            self.emit(ct, "P032", p * math.tan(math.acos(pf)) if p else 0.0, now=now)
            self.emit(ct, "P034", pf + self.n(0.002) if p else 1.0, now=now)
        for bus in ("BUS1", "BUS2"):
            v = 132 * 0.99 * (1 + self.n(0.002))
            for ph in ("P001", "P002", "P003"):
                self.emit(bus, ph, v / SQRT3 * (1 + self.n(0.0015)), now=now)
            self.emit(bus, "P007", self.freq, now=now)
            self.emit(bus, "P013", "normal", now=now)
            self.emit(bus, "P048", self.amb + 9 * (p_t1 / 150) ** 2 + self.n(0.15), now=now)

        # --- breakers ---
        for cb, st in self.cb.items():
            trip = "cb_trip" in A and cb == "F1-CB"
            self.emit(cb, "P014", st, now=now)
            self.emit(cb, "P016", "trip" if trip else "normal", now=now)
            self.emit(cb, "P009", "active" if trip and now - A["cb_trip"] < 6 else "inactive", now=now)
            for p_ in ("P008",):
                self.emit(cb, p_, "inactive", now=now)
            self.emit(cb, "P010", "normal", now=now)
            self.emit(cb, "P011", "normal", now=now)
            self.emit(cb, "P015", "normal", now=now)
            self.emit(cb, "P027", "healthy", now=now)
            self.emit(cb, "P030", "healthy", now=now)
            if ASSETS[cb]["class"] == "CB":
                self.emit(cb, "P029", "permitted", now=now)
            self.emit(cb, "P040", self.cb_ops[cb], now=now)
            if "sf6_leak" in A and cb == "L1-CB":
                self.sf6[cb] -= 0.045
            else:
                self.sf6[cb] += (36.0 - self.sf6[cb]) * 0.002
            d = self.sf6[cb] + self.n(0.015)
            self.emit(cb, "P019", d, now=now)
            self.emit(cb, "P020", "active" if d < 32.5 else "inactive", now=now)
            # model estimate from the compensated density trend (scenario is time-accelerated)
            leaking = "sf6_leak" in A and cb == "L1-CB" and now - A["sf6_leak"] > 20
            self.emit(cb, "P046", 8.5 + self.n(0.2) if leaking else 0.12 + abs(self.n(0.05)), now=now)

        # --- disconnectors ---
        for a in ASSETS.values():
            if a["class"] != "DS":
                continue
            ds = a["asset_id"]
            self.emit(ds, "P017", "closed", now=now)
            self.emit(ds, "P029", "permitted", now=now)
            if "P018" in a["parameters"]:
                self.emit(ds, "P018", "open", now=now)
            bay = a["bay_id"]
            i = bay_amps.get(bay, 300.0)
            rise = 14 * (i / 2000) ** 2 * 10
            if ds == "A-89S" and "isolator_hotspot" in A:
                self.hot = min(self.hot + 0.6, 38)
            extra = self.hot if ds == "A-89S" else 0
            self.emit(ds, "P049", self.amb + rise + extra + self.n(0.2), now=now)

        # --- transformers ---
        loads = {"T1": p_t1 / 0.95 / 160, "T2": p_t2 / 0.95 / 40, "T3": p_t2 / 2 / 0.95 / 20, "T4": p_t2 / 2 / 0.95 / 20}
        for t, k in loads.items():
            fans = self.fans.get(t)
            if fans is not None:
                if "tr_cooling" in A and t == "T1":
                    fans = "fault"
                elif self.oil[t] > 58:
                    fans = "on"
                elif self.oil[t] < 52:
                    fans = "off"
                self.fans[t] = fans
            factor = 0.78 if fans == "on" else (1.55 if fans == "fault" else 1.0)
            target = self.amb + 52 * ((1 + 5 * k * k) / 6) ** 0.8 * factor
            self.oil[t] += (target - self.oil[t]) * (0.03 if t == "T1" and "tr_cooling" in A else 0.02)
            wind = self.oil[t] + 20 * k ** 1.6
            if not ("sensor_offline" in A and t == "T1"):
                self.emit(t, "P021", self.oil[t] + self.n(0.1), now=now)
            self.emit(t, "P022", wind + self.n(0.15), now=now)
            self.emit(t, "P023", 60 + 0.25 * (self.oil[t] - 20) + self.n(0.1), now=now)
            self.emit(t, "P036", k * 100 + self.n(0.2), now=now)
            self.emit(t, "P031", k * 0.95 * ASSETS[t]["ratings"]["rated_mva"], now=now)
            self.emit(t, "P032", k * 0.31 * ASSETS[t]["ratings"]["rated_mva"], now=now)
            self.emit(t, "P034", 0.95 + self.n(0.002), now=now)
            self.emit(t, "P012", "normal", now=now)
            self.emit(t, "P028", "normal", now=now)
            self.emit(t, "P030", "healthy", now=now)
            if t in ("T1", "T2"):
                self.emit(t, "P024", "normal", now=now)
                self.emit(t, "P025", "normal", now=now)
                self.emit(t, "P054", fans, now=now)
                g = self.dga[t]
                for gas, base in zip(("H2", "CH4", "C2H2", "C2H4", "C2H6", "CO", "CO2"), g):
                    self.emit(t, "P052", max(0.0, base * (1 + self.n(0.01))), comp=gas, now=now)

        # --- GIS (220 kV, SF6) handled with breakers above; DC system ---
        if "dc_charger" in A:
            self.dcv += (205 - self.dcv) * 0.02 - 0.05
        else:
            self.dcv += (232 - self.dcv) * 0.1
        self.emit("DCDB", "P026", self.dcv + self.n(0.15), now=now)
        self.emit("CTRL", "P028", "normal", now=now)

        # --- IoT demo (gateway-dependent) ---
        gw_up = "gateway_offline" not in A
        self.emit("GW-01", "P087", "online" if gw_up else "offline", now=now)
        if gw_up:
            self.emit("WS-01", "P066", self.amb, now=now)
            self.emit("WS-01", "P067", 62 - 1.2 * (self.amb - 24) + self.n(0.3), now=now)
            self.emit("WS-01", "P076", 0.0, now=now)
        STORE.flush()


SIM = Simulator()
