# Engineering Simulation Platform

A pragmatic, local-first platform for organising benign polymer / materials
engineering simulation work: projects, geometry files, versioned material
properties, laboratory environment data, a verified 1D finite-element
benchmark, and seeded Monte Carlo uncertainty studies — with results stored
and browsable in a web UI.

**Version:** 0.1 (development / demonstration release)
**Stack:** FastAPI + SQLAlchemy + SQLite (backend) · React + TypeScript +
Vite + Three.js (web frontend) · PySide6 shell (desktop stub)

## Safety boundary

This platform is for **benign materials only**: polymers, silicone, epoxy
and thermoplastics in ordinary laboratory / engineering contexts.

Out of scope, by design, and not to be added:

- any material outside that benign list, and any model or parameter
  for such materials;
- any prediction of how or when a component breaks;
- safety-critical, medical, or regulatory decision-making.

Material values shipped in `sample_data/` are illustrative example values
only. They are not design data. Always use measured or manufacturer data,
with its source recorded, for real work, and validate results independently
before acting on them.

## Features in v0.1

- **Projects** — create and list projects; attach geometry, materials,
  environment data, analyses and results to a project.
- **Geometry**
  - STL: real parser (ASCII and binary). Triangle count, bounding box,
    surface area, signed volume, watertight / manifold checks are computed
    from the actual mesh and shown in a Three.js preview.
  - STEP: the file is stored and basic header metadata is extracted by
    the backend; the 3D preview tessellates it in the browser with
    OpenCascade compiled to WebAssembly (`occt-import-js`, lazy-loaded
    only when a STEP file is selected, bundled for offline use). Preview
    coordinates are millimetres, converted from the units declared in
    the file. A sample is at `sample_data/cad/sample_box.step`.
- **Materials** — versioned material records (edits create a new version,
  old versions stay readable), with unit validation against an allowlist
  (e.g. `kg/m3`, `Pa`, `MPa`, `GPa`, dimensionless `-`).
- **Environment data** — CSV upload with validation (required columns,
  numeric ranges, timestamp parsing, row-level error reporting) for
  laboratory temperature / relative-humidity series.
- **Analysis benchmark** — 1D bar finite-element solver (uniform and
  tapered cross-section) checked against the analytical solution; this is
  the verification benchmark for the solver plumbing, not a general
  structural-analysis tool.
- **Uncertainty** — seeded Monte Carlo over simple, safe model forms
  (`sum`, `product`, `identity` — no expression evaluation), reporting
  mean, standard deviation and percentiles. Same seed ⇒ same results.
- **Results** — analysis and Monte Carlo runs are persisted with their
  inputs, so a result can be traced back to the exact material version,
  geometry and parameters that produced it.
- **Desktop stub** — a PySide6 shell in `apps/desktop/` that starts the
  backend if needed and hosts the web UI in a window. Not packaged yet.

## Quickstart

Prerequisites: Python 3.11+ and Node.js 18+ (with npm).

### Linux / macOS

```bash
cd engineering-simulation-platform
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

In a second terminal:

```bash
cd engineering-simulation-platform/apps/web
npm install
npm run dev
```

Then open <http://localhost:5173>.

### Windows (PowerShell)

```powershell
cd engineering-simulation-platform
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

In a second PowerShell window:

```powershell
cd engineering-simulation-platform\apps\web
npm install
npm run dev
```

Then open <http://localhost:5173>.

Notes:

- The backend API is served at `http://127.0.0.1:8000` (interactive docs
  at `/docs`). The frontend calls it same-origin: Vite proxies `/api` and
  `/health` to `:8000` in development; override with `VITE_API_BASE`
  only for a backend on another origin (see `apps/web/.env.example`).
- Data (SQLite database, uploaded files) lives under `data/` by default;
  override with `ESP_DATA_DIR` (see `.env.example`). `data/` is git-ignored.
- If PowerShell blocks the venv activation script, run
  `Set-ExecutionPolicy -Scope Process RemoteSigned` in that window first,
  or call `.venv\Scripts\python.exe` / `.venv\Scripts\uvicorn.exe` directly.

## Windows executable (single .exe, no Python/Node needed)

The app is packaged as one self-contained file,
`EngineeringSimulationPlatform.exe` (PyInstaller onefile: backend +
built frontend + sample data inside). Double-click it: a console window
opens showing the address, your default browser opens the app at
<http://127.0.0.1:8765> (next free port if 8765 is busy — the console
shows the actual address), and closing the console window or pressing
Ctrl+C stops it. The console is deliberate: it is the on/off switch and
shows any startup error instead of failing silently.

Your data is **not** stored next to the exe. Projects, uploads and logs
live in `%LOCALAPPDATA%\EngineeringSimulationPlatform`
(typically `C:\Users\<you>\AppData\Local\EngineeringSimulationPlatform`),
so replacing the exe with a newer build keeps your data. The server
binds to `127.0.0.1` only — it is not reachable from other computers.

### Getting the exe (GitHub Actions)

PyInstaller cannot cross-compile, so the Windows exe is built on a
Windows runner by `.github/workflows/build-windows-exe.yml` (it also
runs the backend tests and smoke-tests the exe before uploading it):

1. Push this repository to GitHub.
2. On GitHub, open the repo → **Actions** → **Build Windows exe** →
   the latest run (or **Run workflow** to start one manually).
3. Under **Artifacts**, download
   **EngineeringSimulationPlatform-windows** and unzip it.
4. Run `EngineeringSimulationPlatform.exe`.

**SmartScreen warning:** the exe is not code-signed, so Windows may
show "Windows protected your PC" the first time. Click **More info** →
**Run anyway**. This is expected for unsigned software you built
yourself from this source; only run exes from your own repository's
Actions runs (or your own local build below).

### Building the exe yourself on Windows

With Python 3.12 and Node 20 installed, from the repo root in PowerShell:

```powershell
cd apps\web; npm ci; npm run build; cd ..\..
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -r packaging\requirements-packaging.txt
.venv\Scripts\python.exe -m PyInstaller packaging\EngineeringSimulationPlatform.spec --noconfirm
.\dist\EngineeringSimulationPlatform.exe
```

Optional flags: `--no-browser`, `--port 9000`, `--data-dir D:\ESP-data`.

## Demo workflow: `Polymer_Benchmark_01`

A five-minute end-to-end check using only the shipped sample data:

1. Start backend and frontend as above; open <http://localhost:5173>.
2. Create a project named **`Polymer_Benchmark_01`**.
3. **Geometry:** upload `sample_data/cad/polymer_tensile_specimen.stl`.
   Confirm the reported triangle count, bounding box
   (100 × 20 × 3 mm) and watertight status, and rotate the 3D preview.
   Optionally also upload `sample_data/cad/sample_box.step` (a
   10 × 10 × 10 mm cube, 12 triangles) and confirm it renders in the
   3D preview after a brief "Tessellating STEP…" pause.
4. **Materials:** create a material from
   `sample_data/materials/epoxy_sample.json` (and, if you like,
   `silicone_sample.json`). Note the values are illustrative. Edit a
   property and confirm a new version appears while the old one remains.
   Try an invalid unit (e.g. `furlongs`) and confirm it is rejected.
5. **Environment:** upload
   `sample_data/environment/lab_environment_sample.csv`
   (48 hourly laboratory temperature / humidity rows) and confirm the
   series is accepted and plotted / summarised.
6. **Analysis:** run the 1D bar benchmark (uniform, then tapered) and
   compare the numerical tip displacement against the analytical value
   shown alongside it. Refine the element count and watch the tapered-bar
   error shrink (see `docs/validation/verification_plan.md`).
7. **Uncertainty:** run a Monte Carlo study (e.g. `product` of two normal
   inputs) with a fixed seed; run it again with the same seed and confirm
   identical summary statistics, then change the seed and confirm they move.
8. **Results:** open the results list for the project and confirm both runs
   are stored with their inputs and timestamps.

If all eight steps behave as described, the v0.1 stack is working.

Sample data can be regenerated deterministically at any time:

```bash
python scripts/generate_sample_data.py
```

## Running tests

Backend (from the repository root, venv active):

```bash
pytest
```

Frontend (type-check + production build):

```bash
cd apps/web
npm run build
```

## Project structure

```text
engineering-simulation-platform/
├── README.md                  this file
├── .env.example               documented environment variables
├── backend/                   FastAPI + SQLAlchemy + SQLite API
├── apps/
│   ├── web/                   React + TypeScript + Vite + Three.js UI
│   └── desktop/               PySide6 desktop shell (stub, not packaged)
├── docs/
│   ├── requirements/          software requirements specification
│   ├── architecture/          system architecture, DB schema, API contract
│   ├── validation/            verification plan, experimental validation
│   ├── decision_log.md        why things are the way they are
│   ├── development_environment.md
│   └── release_checklist.md
├── sample_data/               benign demo geometry / environment / materials
├── scripts/
│   └── generate_sample_data.py
└── tests/                     backend test suite
```

## Deferred beyond v0.1

Deliberately not in v0.1 (see `docs/decision_log.md`):

- backend CAD-kernel integration (STEP preview tessellation runs in the
  browser via OpenCascade WASM; the backend still stores STEP metadata only);
- general meshing (Gmsh) and 2D/3D finite-element analysis;
- database migrations (Alembic) — v0.1 uses `create_all`;
- user accounts, authentication and multi-user / hosted deployment;
- arbitrary user expressions in Monte Carlo models;
- packaged desktop installers (the desktop app is a runnable stub);
- cloud storage, job queues and long-running / parallel solves.

## Publishing to GitHub

> Placeholder: add the repository URL here once the project is pushed,
> e.g. `https://github.com/<owner>/engineering-simulation-platform`,
> together with clone instructions and the chosen licence. Before the
> first push, walk `docs/release_checklist.md` (in particular: no `.env`,
> no `data/`, no databases or uploaded files in git).
