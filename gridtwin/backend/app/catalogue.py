"""SIXDX GridTwin parameter catalogue: 90 parameter types (P001-P090).

Fields per definition follow the spec (section 4): parameter_id, name, unit, data type,
applicable asset classes, priority, sample cadence, preferred source.
`mvp` marks the 40 core types implemented in the demo; `iot_demo` marks the 4 optional
IoT environment types (not counted in the 40). Every other type is "not configured".
"""

# Asset classes used by the asset register (assets.py):
# TR transformer, CB circuit breaker, GIS gas-insulated switchgear, DS disconnector/isolator
# (with integrated earth switch where fitted), CT instrument transformer / bay metering point,
# LA surge arrester, BUS busbar, DCBUS DC distribution, CHG battery charger, BAT battery,
# PANEL control/LV panel, BLDG building, WS weather station, GW IoT gateway, SENS wireless sensor.

# (id, name, classes, unit, dtype, source, cadence_s, cadence_label)
# dtype: "num" for measured values, "state" for discrete/event states (states listed in `states`).
_P1 = [
    (1, "R-phase voltage", "CT BUS", "kV", "num", "PT/CVT via IED", 2, "1-2 s"),
    (2, "Y-phase voltage", "CT BUS", "kV", "num", "PT/CVT via IED", 2, "1-2 s"),
    (3, "B-phase voltage", "CT BUS", "kV", "num", "PT/CVT via IED", 2, "1-2 s"),
    (4, "R-phase current", "CT", "A", "num", "CT via IED", 2, "1-2 s"),
    (5, "Y-phase current", "CT", "A", "num", "CT via IED", 2, "1-2 s"),
    (6, "B-phase current", "CT", "A", "num", "CT via IED", 2, "1-2 s"),
    (7, "Grid frequency", "CT BUS", "Hz", "num", "IED / meter", 2, "1-2 s"),
    (8, "Overcurrent fault", "CB GIS", "", "state:active,inactive", "Protection relay", 0, "Event"),
    (9, "Earth fault", "CB GIS", "", "state:active,inactive", "Protection relay", 0, "Event"),
    (10, "Overvoltage", "CB GIS", "", "state:alarm,normal", "Protection relay", 0, "Event"),
    (11, "Undervoltage", "CB GIS", "", "state:alarm,normal", "Protection relay", 0, "Event"),
    (12, "Differential protection", "TR", "", "state:trip,normal", "Protection relay", 0, "Event"),
    (13, "Busbar protection", "BUS", "", "state:trip,normal", "Protection relay", 0, "Event"),
    (14, "Circuit breaker position", "CB GIS", "", "state:open,closed,intermediate,unknown", "Auxiliary contacts / IED", 0, "Change"),
    (15, "Circuit breaker failure", "CB GIS", "", "state:fault,normal", "Protection relay", 0, "Event"),
    (16, "Circuit breaker trip status", "CB GIS", "", "state:trip,normal", "IED / relay", 0, "Event"),
    (17, "Isolator position", "DS", "", "state:open,closed,intermediate,unknown", "Auxiliary contacts", 0, "Change"),
    (18, "Earth switch position", "DS", "", "state:open,closed,intermediate,unknown", "Auxiliary contacts", 0, "Change"),
    (19, "SF6 gas density", "CB GIS", "kg/m3", "num", "Density monitor", 30, "10-60 s"),
    (20, "SF6 low-density lockout", "CB GIS", "", "state:active,inactive", "Density switch / IED", 0, "Event"),
    (21, "Transformer oil temperature", "TR", "°C", "num", "OTI / digital monitor", 10, "5-30 s"),
    (22, "Transformer winding temperature", "TR", "°C", "num", "WTI / fiber / model", 10, "5-30 s"),
    (23, "Transformer oil level", "TR", "%", "num", "Level gauge / switch", 10, "5-30 s"),
    (24, "Buchholz relay status", "TR", "", "state:alarm,trip,normal", "Buchholz relay", 0, "Event"),
    (25, "Pressure relief device status", "TR", "", "state:operated,normal", "PRD contact", 0, "Event"),
    (26, "DC control supply voltage", "DCBUS", "V DC", "num", "DC transducer / charger", 2, "1-5 s"),
    (27, "Trip circuit health", "CB GIS", "", "state:healthy,fault", "Trip supervision relay", 0, "Event"),
    (28, "Fire detection", "TR BLDG", "", "state:fire,normal", "Fire system", 0, "Event"),
    (29, "Electrical interlock status", "CB DS", "", "state:permitted,blocked,unknown", "BCU / IED", 0, "Change"),
    (30, "Protection relay health", "CB GIS TR", "", "state:healthy,fault", "IED self-diagnostics", 0, "Event"),
]
_P2 = [
    (31, "Active power", "CT TR", "MW", "num", "Energy meter / IED", 2, "1-2 s"),
    (32, "Reactive power", "CT TR", "MVAr", "num", "Energy meter / IED", 2, "1-2 s"),
    (33, "Apparent power", "CT TR", "MVA", "num", "Energy meter / IED", 2, "1-2 s"),
    (34, "Power factor", "CT TR", "PF", "num", "Meter / IED", 2, "1-2 s"),
    (35, "Energy import / export", "CT TR", "MWh", "num", "Energy meter", 60, "1-60 s"),
    (36, "Transformer loading", "TR", "% rated MVA", "num", "Calculated from rating & MVA", 2, "1-2 s"),
    (37, "Voltage harmonics", "BUS CT", "THD %", "num", "Power quality meter", 10, "1-10 s"),
    (38, "Current harmonics", "CT", "THD %", "num", "Power quality meter", 10, "1-10 s"),
    (39, "Phase imbalance", "BUS CT", "%", "num", "IED / PQ meter", 10, "1-10 s"),
    (40, "Circuit breaker operation count", "CB GIS", "count", "num", "Counter / IED", 0, "Event"),
    (41, "Circuit breaker opening time", "CB GIS", "ms", "num", "Breaker monitor / event capture", 0, "Per operation"),
    (42, "Circuit breaker closing time", "CB GIS", "ms", "num", "Breaker monitor / event capture", 0, "Per operation"),
    (43, "Breaker contact wear", "CB GIS", "% wear index", "num", "OEM stress / wear model", 0, "Per operation"),
    (44, "Spring charging status", "CB", "", "state:charged,discharged", "Limit switch / IED", 0, "Change"),
    (45, "Spring charging motor current", "CB", "A", "num", "Motor current monitor", 0, "Per operation"),
    (46, "SF6 gas leakage rate", "CB GIS", "%/year", "num", "Density trend / model", 60, "Periodic estimate"),
    (47, "Partial discharge", "GIS TR CT", "pC", "num", "PD monitor", 30, "Local features"),
    (48, "Busbar joint temperature", "BUS", "°C", "num", "Fixed thermal sensor", 10, "5-30 s"),
    (49, "Isolator contact temperature", "DS", "°C", "num", "Fixed thermal sensor", 10, "5-30 s"),
    (50, "Cable termination temperature", "PANEL", "°C", "num", "Fixed thermal sensor", 10, "5-30 s"),
    (51, "Transformer vibration", "TR", "mm/s RMS", "num", "Vibration sensor", 30, "Local features"),
    (52, "Dissolved gas analysis (DGA)", "TR", "ppm", "num", "Online DGA instrument / lab", 60, "Instrument"),
    (53, "Transformer oil moisture", "TR", "ppm", "num", "Oil moisture monitor", 60, "Instrument"),
    (54, "Transformer cooling fan status", "TR", "", "state:on,off,fault", "Auxiliary / controller", 0, "Change"),
    (55, "Transformer oil pump status", "TR", "", "state:on,off,fault", "Auxiliary / controller", 0, "Change"),
    (56, "OLTC tap position", "TR", "tap", "num", "Tap indicator / controller", 0, "Change"),
    (57, "Bushing leakage current", "TR", "mA", "num", "Bushing monitor", 60, "Instrument"),
    (58, "Surge arrester leakage current", "LA", "mA", "num", "Arrester monitor", 30, "10-60 s"),
    (59, "Lightning arrester operation count", "LA", "count", "num", "Surge counter", 0, "Event"),
    (60, "Battery state of charge", "BAT", "%", "num", "Battery monitor / model", 60, "30-60 s"),
    (61, "Battery temperature", "BAT", "°C", "num", "Battery monitor", 60, "30-60 s"),
    (62, "Battery internal resistance", "BAT", "mΩ", "num", "Battery analyzer", 60, "Instrument"),
    (63, "Battery charger status", "CHG", "", "state:healthy,fault", "Charger controller", 0, "Event"),
    (64, "Breaker mechanism pressure", "CB", "bar", "num", "Pressure transducer", 10, "5-30 s"),
    (65, "DC earth leakage / insulation", "DCBUS", "kΩ", "num", "DC insulation monitor", 30, "Event / 10-60 s"),
]
_P3 = [
    (66, "Ambient temperature", "WS", "°C", "num", "Temperature sensor", 30, "30-60 s"),
    (67, "Ambient humidity", "WS", "% RH", "num", "Humidity sensor", 30, "30-60 s"),
    (68, "Wind speed", "WS", "m/s", "num", "Anemometer", 30, "30-60 s"),
    (69, "Wind direction", "WS", "°", "num", "Wind vane", 30, "30-60 s"),
    (70, "Rainfall", "WS", "mm", "num", "Rain gauge", 30, "30-60 s"),
    (71, "Atmospheric pressure", "WS", "hPa", "num", "Barometer", 30, "30-60 s"),
    (72, "Dust concentration", "WS BLDG", "µg/m3", "num", "PM sensor", 30, "30-60 s"),
    (73, "Ambient noise level", "WS", "dB(A)", "num", "Sound level sensor", 30, "30-60 s"),
    (74, "Solar radiation", "WS", "W/m2", "num", "Pyranometer", 30, "30-60 s"),
    (75, "Yard illumination", "WS", "lx", "num", "Light sensor", 30, "30-60 s"),
    (76, "Waterlogging detection", "WS", "mm", "num", "Water level sensor", 30, "Change / 30 s"),
    (77, "Control room temperature", "BLDG", "°C", "num", "Temperature sensor", 30, "30-60 s"),
    (78, "Control room humidity", "BLDG", "% RH", "num", "Humidity sensor", 30, "30-60 s"),
    (79, "Control panel temperature", "PANEL", "°C", "num", "Temperature sensor", 30, "30-60 s"),
    (80, "Panel door status", "PANEL", "", "state:open,closed", "Magnetic contact", 0, "Change"),
    (81, "Unauthorized entry", "WS", "", "state:detected,clear", "Access / CCTV / PIR", 0, "Event"),
    (82, "Personnel PPE compliance", "WS", "", "state:compliant,possible violation", "Edge vision model", 0, "Event"),
    (83, "Personnel presence", "WS", "count", "num", "Edge vision model", 30, "Event / 30 s"),
    (84, "Animal intrusion", "WS", "", "state:detected,clear", "Edge vision model", 0, "Event"),
    (85, "Yard lighting status", "WS", "", "state:on,off,fault", "Lighting controller", 0, "Change"),
    (86, "HVAC status", "BLDG", "", "state:on,off,fault", "HVAC controller", 0, "Change"),
    (87, "IoT gateway connectivity", "GW", "", "state:online,offline", "Heartbeat monitor", 10, "10-30 s"),
    (88, "Wireless sensor battery level", "SENS", "%", "num", "Sensor telemetry", 60, "Instrument"),
    (89, "Wireless signal strength", "GW", "dBm", "num", "Gateway telemetry", 30, "30-60 s"),
    (90, "Data communication latency", "GW", "ms", "num", "Network monitor", 10, "10-30 s"),
]

MVP_IDS = set(range(1, 31)) | {31, 32, 34, 36, 40, 46, 48, 49, 52, 54}
IOT_DEMO_IDS = {66, 67, 76, 87}
PRIORITY = {**{i: "P1" for i in range(1, 31)}, **{i: "P2" for i in range(31, 66)}, **{i: "P3" for i in range(66, 91)}}


def pid(n: int) -> str:
    return f"P{n:03d}"


def _build():
    out = {}
    for rows in (_P1, _P2, _P3):
        for n, name, classes, unit, dtype, source, cad, cad_label in rows:
            states = dtype.split(":", 1)[1].split(",") if dtype.startswith("state") else None
            out[pid(n)] = {
                "parameter_id": pid(n),
                "number": n,
                "name": name,
                "asset_classes": classes.split(),
                "unit": unit,
                "data_type": "state" if states else "number",
                "states": states,
                "priority": PRIORITY[n],
                "source_type": source,
                "cadence_s": cad,
                "cadence": cad_label,
                "configured": n in MVP_IDS or n in IOT_DEMO_IDS,
                "scope": "mvp" if n in MVP_IDS else ("iot_demo" if n in IOT_DEMO_IDS else "not_configured"),
            }
    return out


CATALOGUE = _build()

assert len(CATALOGUE) == 90
assert sum(1 for p in CATALOGUE.values() if p["priority"] == "P1") == 30
assert sum(1 for p in CATALOGUE.values() if p["priority"] == "P2") == 35
assert sum(1 for p in CATALOGUE.values() if p["priority"] == "P3") == 25
assert len(MVP_IDS) == 40

# DGA (P052) is a parameter family: one tag per gas.
DGA_GASES = ["H2", "CH4", "C2H2", "C2H4", "C2H6", "CO", "CO2"]
