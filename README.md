# Substation Digital Twin

Interactive 3D web digital twin of a 220 / 132 / 33 / 11 kV substation, built from an NVIDIA Omniverse USD model.
It shows the yard in 3D with animated current flow on every conductor, clickable equipment with live (simulated) readings,
breaker operation, a single-line diagram and an event log.

**Fully static and offline:** HTML + JavaScript (three.js r128). No backend, no build step, no CDN, no web fonts.

## Run it

| Where | How |
|---|---|
| GitHub Pages | Repository **Settings → Pages → Source: Deploy from a branch → `main` / `(root)` → Save**. The twin opens at `https://<user>.github.io/<repo>/` after a minute. |
| Your PC | Download / clone, then double-click `index.html` (Chrome, Edge or Firefox). |
| Local server | Double-click `serve.bat` (Windows) → http://localhost:8080, or `python -m http.server 8080` in this folder. |
| Any web host | Copy the folder as it is (IIS, nginx, Apache, Netlify, Azure Static Web Apps, S3). |

Needs a browser with WebGL; a PC with a graphics card is recommended.

## Voltage levels

220 kV line → T1 → 132 kV double bus → T2 → 33 kV GIS → T3 / T4 (33/11 kV) → 11 kV feeders Q1–Q4.

## Files

| File | What it is |
|---|---|
| `index.html` | The whole app: 3D scene, current flow, labels, single-line diagram, controls |
| `twin-data.js` / `twin-data.json` | Equipment names, positions and conductor routes exported from the USD (the page uses the `.js`) |
| `transformer-model.js` | Power transformer 3D model (T1, T2) |
| `gantry-model.js` | Substation gantry 3D model |
| `equipment-models.js` | Breakers, isolators, arresters, CTs, insulators etc. (simplified from the USD) |
| `gis220-model.js` | 220 kV GIS model (reduced to ~240k triangles) |
| `lib/` | three.js r128, OrbitControls, GLTFLoader |
| `serve.bat`, `serve.ps1` | Optional local web server for Windows |
| `.nojekyll` | Tells GitHub Pages to serve the files as they are |

## Notes

Layout, names and conductor routes come from the USD model. Loads, currents and breaker states are **simulated** in the browser;
showing live plant values would need a backend (e.g. SCADA / OPC UA / Modbus → WebSocket).

## Credits and licences

- Transformer 3D model: ["High voltage power transformer"](https://sketchfab.com/3d-models/high-voltage-power-transformer-727bc7bb6777467dbea2ab6e0590bf4a) by [Showdoze](https://sketchfab.com/Showdoze), licensed [CC BY-NC 4.0](http://creativecommons.org/licenses/by-nc/4.0/) — **non-commercial use only**. Textures resized.
- Gantry 3D model: "Substation Gantry" by [vinish.dev](https://vinish.dev/free-3d-models/), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Modified: insulator strings on both faces.
- [three.js](https://threejs.org/) r128 — MIT licence.

## SIXDX GridTwin AI platform (`gridtwin/`)
A server version built to the SIXDX GridTwin AI developer specification: FastAPI backend (90-parameter catalogue, simulated telemetry with quality and stale handling, alarm lifecycle, rule-based diagnostics, document library, Claude copilot, roles, work requests, audit log) and a React + TypeScript dashboard with this 3D twin embedded. All data is SIMULATED; no field-control functions. See [gridtwin/README.md](gridtwin/README.md) and start it with `gridtwin/run.ps1`.
