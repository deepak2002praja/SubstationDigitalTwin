# Builds twin-data.json for the web digital twin from the scene export (layout.json, wires.json).
# Positions are in metres: x east, y up, z north (scene world units / 75.7).
import json, sys, os
SP = sys.argv[1]                       # folder holding layout.json and wires.json
OUT = sys.argv[2]
L = json.load(open(os.path.join(SP, "layout.json")))
W = json.load(open(os.path.join(SP, "wires.json")))
M = 75.7
box = {p["path"][7:]: p for p in L["prims"]}

def bb(name):
    p = box[name]
    return [round(v / M, 2) for v in p["mn"]] + [round(v / M, 2) for v in p["mx"]]

def rng(prefix, nums):
    return [f"{prefix}{n:02d}" if isinstance(n, int) else n for n in nums]

# id, label, kind, level, function, prims, switch(bool)
C = []
def add(i, label, kind, lvl, fn, prims, sw=False):
    C.append(dict(id=i, label=label, kind=kind, lvl=lvl, fn=fn, sw=sw, parts=[dict(n=p, b=bb(p)) for p in prims]))

add("TWR", "220 kV line terminal tower", "tower", "220", "Double-circuit 220 kV transmission line lands here and drops down to the two line bays.", ["_phase_tower/scene_root"])
for b, x in (("L1", "West"), ("L2", "East")):
    w = b == "L1"
    add(f"{b}-89L", f"{b} line isolator", "isolator", "220", "Visible isolation point for the incoming line, with earth switch for maintenance.", ["tower2_21", "tower2_22", "tower2_23"] if w else ["tower2", "tower2_01", "tower2_02"])
    add(f"{b}-GAN", f"{b} line entry gantry", "gantry", "220", "Steel gantry that takes the line conductors off the tower.", ["pull/substation_gantry_01" if w else "pull/substation_gantry"])
    add(f"{b}-LA", f"{b} surge arresters", "arrester", "220", "Divert lightning and switching surges to earth to protect the bay.", ["rework_21", "rework_22", "rework_23"] if w else ["rework_12", "rework_13", "rework_14"])
    add(f"{b}-89A", f"{b} line-side isolator", "isolator", "220", "Isolates the breaker from the line side.", ["tower11_09", "tower11_10", "tower11_11"] if w else ["tower11", "tower11_01", "tower11_02"])
    add(f"{b}-CB", f"{b} circuit breaker", "breaker", "220", "Switches and protects incoming line " + b + ". Trips on line faults.", ["CIRCUIT_BREAKER" if w else "CIRCUIT_BREAKER_01"], True)
    add(f"{b}-89B", f"{b} bus-side isolator", "isolator", "220", "Isolates the breaker from the GIS side.", ["tower11_06", "tower11_07", "tower11_08"] if w else ["tower11_03", "tower11_04", "tower11_05"])
    add(f"{b}-CT", f"{b} current transformers", "ct", "220", "Measure line current for metering and protection relays.", ["equipment_09", "equipment_10", "equipment_11"] if w else ["equipment", "equipment_01", "equipment_02"])
add("GIS", "220 kV GIS hall", "gis", "220", "Gas-insulated switchgear: collects both lines and feeds transformer T1 through breaker GIS-Q0.", ["GIS_Room"], True)
add("T1", "Power transformer T1", "transformer", "220", "Steps 220 kV down to 132 kV for the outdoor double-bus yard.", ["_20KV_Transformer"])
for b, w in (("A", True), ("B", False)):
    add(f"{b}-CT1", f"T1 LV circuit {b} CTs", "ct", "132", "Measure transformer LV current for differential protection.", ["equipment_06", "equipment_07", "equipment_08"] if w else ["equipment_03", "equipment_04", "equipment_05"])
    add(f"{b}-89", f"T1 LV circuit {b} isolator", "isolator", "132", "Isolates T1 LV circuit " + b + ".", ["tower2_06", "tower2_07", "tower2_08"] if w else ["tower2_03", "tower2_04", "tower2_05"])
    add(f"{b}-GAN", f"Bay {b} gantries", "gantry", "132", "Carry the circuit across the yard road into bay " + b + ".", ["pull/substation_gantry_07", "pull/substation_gantry_06"] if w else ["pull/substation_gantry_08", "pull/substation_gantry_05"])
    add(f"{b}-89T", f"Bay {b} isolator", "isolator", "132", "Line-side isolator of bay " + b + ".", ["tower2_09", "tower2_10", "tower2_11"] if w else ["tower2_12", "tower2_13", "tower2_14"])
    add(f"{b}-LA", f"Bay {b} surge arresters", "arrester", "132", "Surge protection at the bay entry.", ["rework_06", "rework_07", "rework_08"] if w else ["rework_03", "rework_04", "rework_05"])
    add(f"{b}-CB", f"Bay {b} circuit breaker", "breaker", "132", "Connects T1 circuit " + b + " to Bus 1.", ["Circuit_Breaker/CIRCUIT_BREAKER_06" if w else "Circuit_Breaker/CIRCUIT_BREAKER_07"], True)
    add(f"{b}-89S", f"Bay {b} bus-side isolators", "isolator", "132", "Isolators on structures between breaker and CTs.", rng("Small_Tower/chhota_tower_", [31, 32, 33] if w else [34, 35, 36]))
    add(f"{b}-CT2", f"Bay {b} CT set", "ct", "132", "Bay current measurement for protection and metering.", ["isulator02_01" if w else "isulator02"])
    add(f"{b}-BI", f"Bay {b} bus post insulators", "post", "132", "Support the bus droppers.", ["__INSULATOR__equipment__12", "__INSULATOR__equipment__13", "__INSULATOR__equipment__05"] if w else ["__INSULATOR__equipment_", "__INSULATOR__equipment__01", "__INSULATOR__equipment__02"])
    add(f"{b}-BC", f"Bus coupler {b}", "breaker", "132", "Ties Bus 1 to Bus 2 at bay " + b + ".", ["Circuit_Breaker/CIRCUIT_BREAKER_08" if w else "Circuit_Breaker/CIRCUIT_BREAKER_09"], True)
add("BUS1", "132 kV Bus 1", "bus", "132", "Main busbar. Fed by T1 bays A and B; feeds T2 and the outgoing feeders.", [])
add("BUS2", "132 kV Bus 2", "bus", "132", "Reserve busbar, energised through the bus couplers.", [])
add("BGAN", "Bus gantries", "gantry", "132", "Hold the strung Bus 1 and Bus 2 conductors.", ["pull/Gantry", "pull/substation_gantry_27", "pull/substation_gantry_28", "pull/substation_gantry_29", "pull/substation_gantry_30", "pull/substation_gantry_31", "pull/substation_gantry_32"])
for b, w in (("C", True), ("D", False)):
    add(f"{b}-BI", f"Bay {b} bus post insulators", "post", "132", "Support the bus droppers.", ["__INSULATOR__equipment__07", "__INSULATOR__equipment__15", "__INSULATOR__equipment__14"] if w else ["__INSULATOR__equipment__06", "__INSULATOR__equipment__04", "__INSULATOR__equipment__03"])
    add(f"{b}-CT2", f"Bay {b} CT set", "ct", "132", "Bay current measurement.", ["isulator02_04" if w else "isulator02_03"])
    add(f"{b}-89S", f"Bay {b} bus-side isolators", "isolator", "132", "Isolators on structures.", rng("Small_Tower/chhota_tower_", [37, 38, 42] if w else [39, 40, 41]))
    add(f"{b}-CB", f"Bay {b} circuit breaker", "breaker", "132", "Feeds transformer T2 from Bus 1 (circuit " + b + ").", ["Circuit_Breaker/CIRCUIT_BREAKER_12" if w else "Circuit_Breaker/CIRCUIT_BREAKER_13"], True)
    add(f"{b}-BC", f"Bus coupler {b}", "breaker", "132", "Ties Bus 1 to Bus 2 at bay " + b + ".", ["Circuit_Breaker/CIRCUIT_BREAKER_10" if w else "Circuit_Breaker/CIRCUIT_BREAKER_11"], True)
    add(f"{b}-LA", f"Bay {b} surge arresters", "arrester", "132", "Surge protection.", ["rework_17", "rework_19", "rework_20"] if w else ["rework_15", "rework_16", "rework_18"])
    add(f"{b}-89", f"Bay {b} isolator", "isolator", "132", "Line-side isolator toward T2.", ["tower2_15", "tower2_16", "tower2_17"] if w else ["tower2_18", "tower2_19", "tower2_20"])
    add(f"{b}-GAN", f"Bay {b} gantries", "gantry", "132", "Carry circuit " + b + " north to transformer T2.", ["pull/substation_gantry_13", "pull/substation_gantry_11"] if w else ["pull/substation_gantry_14", "pull/substation_gantry_12"])
add("T2", "Power transformer T2", "transformer", "132", "Steps 132 kV down to 33 kV for the indoor GIS panels.", ["_3KV_TRANSFORMER"])
add("F1-CB", "Feeder F1 breaker", "breaker", "132", "Outgoing 132 kV feeder F1 from Bus 1, leaving via the centre gantry.", ["Circuit_Breaker/CIRCUIT_BREAKER_19"], True)
add("F1-CT", "Feeder F1 CT set", "ct", "132", "F1 current measurement.", ["isulator02_02"])
add("F1-89S", "Feeder F1 isolators", "isolator", "132", "F1 isolators on structures.", rng("Small_Tower/chhota_tower_", [49, 50, 51, 52, 53, 54]))
add("F1-GAN", "Feeder F1 exit gantry", "gantry", "132", "Line exit for feeder F1.", ["pull/substation_gantry_23"])
add("F2-CB", "Feeder F2 breaker", "breaker", "132", "Outgoing 132 kV feeder F2 from Bus 2, leaving via the south gantry.", ["Circuit_Breaker/CIRCUIT_BREAKER_18"], True)
add("F3-CB1", "Feeder F3 breaker (Bus 1)", "breaker", "132", "Feeds F3 from Bus 1.", ["Circuit_Breaker/CIRCUIT_BREAKER_15"], True)
add("F3-CB2", "Feeder F3 breaker (Bus 2)", "breaker", "132", "Feeds F3 from Bus 2.", ["Circuit_Breaker/CIRCUIT_BREAKER_14"], True)
add("F3-LA", "Feeder F3 surge arresters", "arrester", "132", "Surge protection on F3.", ["rework_09", "rework_10", "rework_11", "rework", "rework_01", "rework_02"])
add("SGAN", "South exit gantry", "gantry", "132", "Line exit for feeders F2 and F3.", ["pull/substation_gantry_24"])
add("CTRL", "Control building", "building", "LV", "Houses the 33 kV GIS panels, the 11 kV switchboard, battery room and AC/DC distribution.", [f"Penel_Room/Cube_{n:02d}" for n in (1,2,3,4,5,6,7,8,10,12,13,14)])
add("G33-2", "33 kV GIS panel board 2", "panel", "33", "Incomer from T2 and bus section of the 33 kV switchboard.", ["New_33kv_GIS_Panel2"], True)
add("G33-1", "33 kV GIS panel board 1", "panel", "33", "Outgoing 33 kV breakers feeding the 33/11 kV transformers T3 and T4.", ["New_33kv_GIS_panal_1"])
add("T3", "Power transformer T3 (33/11 kV)", "transformer", "33", "Steps 33 kV down to 11 kV for the 11 kV distribution feeders Q1 and Q2; shares the 11 kV bus with T4.", ["transformer_low_poly_01"])
add("T4", "Power transformer T4 (33/11 kV)", "transformer", "33", "Steps 33 kV down to 11 kV for the 11 kV distribution feeders Q3 and Q4; shares the 11 kV bus with T3.", ["transformer_low_poly_02"])
add("ACDB", "AC distribution board", "panel", "LV", "Distributes 415 V AC to station loads and battery chargers.", ["ACDB"])
add("CHG", "Battery chargers 1 & 2", "panel", "LV", "Convert AC to DC and keep the battery bank charged.", ["_20V_2nd", "_20V_2nd_01"])
add("BAT", "Station battery bank", "battery", "DC", "Backup DC supply for protection relays and breaker trip coils.", ["New_battery_bank_"])
add("DCDB", "DC distribution board", "panel", "DC", "Distributes DC to relays, trip circuits and SCADA.", ["_20v_battery_charge_DCDB_panal_1"])

# conductors: group -> element id whose current they carry, plus intended flow direction
GW = {
 "Line_Bay_West": ("L1-CB", (0, 0, -1)), "Line_Bay_East": ("L2-CB", (0, 0, -1)),
 "GIS_to_Transformer_220kV": ("T1-HV", (0, 0, -1)),
 "Outgoing_West": ("A-CB", (0, 0, -1)), "Outgoing_East": ("B-CB", (0, 0, -1)),
 "Bay_A_East": ("A-CB", (0, 0, -1)), "Bay_B_East": ("B-CB", (0, 0, -1)),
 "Bay_A_East_Coupler": ("A-BC", (0, 0, -1)), "Bay_B_East_Coupler": ("B-BC", (0, 0, -1)),
 "Bay_C_West_Coupler": ("C-BC", (0, 0, -1)), "Bay_D_West_Coupler": ("D-BC", (0, 0, -1)),
 "Bus1_Strung": ("BUS1", (-1, 0, 0)), "Bus2_Strung": ("BUS2", (-1, 0, 0)),
 "Bay_C_West": ("C-CB", (0, 0, 1)), "Bay_D_West": ("D-CB", (0, 0, 1)),
 "Line_Gantry11_to_13": ("C-CB", (0, 0, 1)), "Gantry11_to_T2_HV": ("C-CB", (0, 0, 1)), "T1_LV_to_Bay_B": ("B-CB", (0, 0, -1)), "CSE_to_GIS_West": ("L1-CB", (0, 0, -1)), "Line_Gantry12_to_14": ("D-CB", (0, 0, 1)),
}
wires = []
for g, curves in W.items():
    for c in curves:
        zm = sum(p[2] for p in c) / len(c)
        if g == "Centre_Bay_West":
            e, d = ("F1-CB", (0, 0, 1)) if zm > -97 else ("F2-CB", (0, 0, -1))
        elif g == "Centre_Bay_East":
            e, d = ("F3", (0, 0, -1))
        elif g in GW:
            e, d = GW[g]
        else:
            continue
        a, b = c[0], c[-1]
        dot = sum((b[i] - a[i]) * d[i] for i in range(3))
        if dot < 0: c = c[::-1]
        wires.append(dict(e=e, p=c, g=g))
_sp = os.path.join(sys.argv[1], "strings.json")
STR = json.load(open(_sp)) if os.path.exists(_sp) else []
json.dump(dict(components=C, wires=wires, strings=STR), open(OUT, "w"), separators=(",", ":"))
print(len(C), "components", len(wires), "wires", os.path.getsize(OUT), "bytes")
