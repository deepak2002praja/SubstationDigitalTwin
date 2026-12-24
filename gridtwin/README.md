# SIXDX GridTwin AI — switchyard digital twin (Demo MVP, phase 1)

Browser-based 3D asset-intelligence platform built to the *SIXDX GridTwin AI developer specification v1.0*.
**All telemetry, thresholds and diagnostics are SIMULATED.** Nothing here is approved by a qualified electrical team,
and the platform has **no field-control functions** (read-only decision support next to SCADA and protection).

## Run

```powershell
./run.ps1
```
Open http://localhost:8800 and sign in as **SIXDX** (administrator, full access). Add more users in Admin → Users. For development, `npm run dev` in `frontend/` (port 5173, proxies to the backend).

### Claude copilot credentials
The copilot calls **Claude Opus 5.5** (`claude-opus-5-5`) through the Anthropic SDK, with server-side refusal fallback on.
Sign in with the Anthropic CLI (`ant auth login`, a Claude Console account) or set `ANTHROPIC_API_KEY`
in the shell that starts the backend. Without credentials, everything else works and the copilot says the credentials are missing.

## What is implemented (spec section 16, phase 1)
| Spec | Implemented |
|---|---|
| M01 3D switchyard | Existing three.js twin embedded; asset ids bound to model nodes; search, bay/equipment/status filters; status rings from the platform; breaker states from the platform; selection opens the asset panel |
| M02 Live data | Ingestion pipeline: validation, units, UTC observed/received time, quality (GOOD/UNCERTAIN/INVALID/STALE), de-duplication, out-of-order handling, stale detection (missing is never "normal"); WebSocket live channel with lost-connection banner |
| M03 Dashboard | Site KPIs, status counts, alarm summary, health + data coverage, trends (multi-series, gaps, event markers, CSV export for permitted roles), full 90-type catalogue |
| Catalogue | 90 definitions (30 P1 / 35 P2 / 25 P3). The 40 MVP types are simulated live; P066/P067/P076/P087 as IoT demo; others "not configured" |
| M04 Alarms | Versioned threshold profile, persistence, hysteresis, severity, lifecycle raised → acknowledged → investigating → closed, append-only history, correlation and duplicate counts, stale data never clears an alarm |
| M05/M06 Diagnostics | Rule-based hypotheses (transformer thermal, SF6 gas, hotspot, DC supply, sensor/gateway loss, protection operation) with supporting / contradicting / missing evidence, confidence, rule version and engineer review |
| M07 Copilot | Claude with read-only tools (telemetry, history, alarms, diagnostics, document search); answers separate live data / documents / assessment; refuses switching or protection changes; logged |
| Documents | Versioned, section-chunked store; only released + current revisions, role- and class-filtered (lexical BM25 now; pgvector/Qdrant in the pilot). Demo documents are labelled DEMO, not OEM |
| M11 (basic) | Draft work requests from diagnostics → submit → approve/reject → close |
| Users & roles | One built-in SIXDX administrator; admins add users with roles viewer, operator, engineer, approver, admin, auditor (no passwords yet; SSO/MFA in pilot); audit log |
| Scenarios | Admin → Simulation: F1 trip, T1 cooling failure, L1 SF6 leak, T1 sensor offline, gateway offline, DC charger fault, isolator hotspot |

## Not in this phase
PostgreSQL/TimescaleDB, MQTT and Docker (SQLite + in-process simulator stand in), real protocol adapters (IEC 61850, OPC UA, Modbus, DNP3, IEC 104),
vector RAG, health/risk consequence scoring, predictive models (M09), 3D SOP animations (M10), CMMS integration, AR/VR (M12), SSO/MFA.

## Layout
- `backend/app` — FastAPI: `catalogue.py`, `assets.py`, `telemetry.py`, `simulator.py`, `alerts.py`, `diagnostics.py`, `docs.py`, `copilot.py`, `main.py`
- `backend/docs` — document library (Markdown with front matter)
- `frontend/src` — React + TypeScript dashboard
- `twin/` — the three.js twin (`?embed=1` mode for the dashboard)

Model credits: transformer "High voltage power transformer" by Showdoze (CC BY-NC 4.0); gantry "Substation Gantry" by vinish.dev (CC BY 4.0), modified.
