# System Architecture — v0.1

## Overview

Local-first, single-user, three processes at most:

```text
┌────────────────────────────┐        HTTP/JSON        ┌──────────────────────────┐
│  Web UI                    │  ─────────────────────▶ │  Backend API             │
│  React + TypeScript + Vite │   http://127.0.0.1:8000 │  FastAPI (uvicorn)       │
│  Three.js STL preview      │  ◀───────────────────── │  SQLAlchemy ORM          │
│  http://localhost:5173     │                         │                          │
└─────────────▲──────────────┘                         └──────┬───────────┬───────┘
              │ QWebEngineView                                │           │
┌─────────────┴──────────────┐                         ┌──────▼─────┐ ┌───▼────────────┐
│  Desktop shell (stub)      │  starts backend if      │  SQLite DB │ │  Uploaded files │
│  PySide6                   │  not already running    │  data/*.db │ │  data/uploads/  │
└────────────────────────────┘                         └────────────┘ └────────────────┘
```

The desktop shell contains no business logic: it supervises the backend
process and hosts the same web UI a browser would show. Anything that
works in the browser works in the shell, and vice versa.

## Components

### Backend (`backend/`)

- **FastAPI application** (`backend.main:app`) — routing, request /
  response schemas (Pydantic), validation errors as descriptive JSON.
- **Domain services** — STL parser (ASCII + binary, mesh statistics,
  manifold check), STEP header-metadata extractor, environment-CSV
  validator, 1D bar FEM solver + analytical solutions, seeded Monte
  Carlo engine (fixed `sum` / `product` / `identity` forms only).
- **Persistence** — SQLAlchemy models over SQLite; tables created with
  `create_all` at startup in v0.1 (decision D8). Uploaded files are
  stored on disk under the data directory; the database holds their
  metadata and computed statistics, not file blobs.
- **Configuration** — environment variables only (see `.env.example`):
  `ESP_DATA_DIR` for the data directory. No secrets are needed in v0.1
  (no auth, local only).

### Frontend (`apps/web/`)

- React + TypeScript, built/served by Vite (dev server on port 5173).
- Talks to the backend over HTTP/JSON; base URL from `VITE_API_BASE`,
  default `http://127.0.0.1:8000`.
- **Three.js** used directly (not React Three Fiber, decision D5) for the
  STL preview: buffer geometry built from parsed mesh data, orbit
  controls, fit-to-bounding-box camera, explicit disposal on unmount.
- Views: project list/detail, geometry upload + preview + statistics,
  materials with version history, environment upload + summary,
  analysis benchmark, Monte Carlo, results list/detail.

### Desktop shell (`apps/desktop/`)

- PySide6 `QMainWindow` with a `QWebEngineView` pointed at the frontend
  dev URL (`http://127.0.0.1:5173`).
- On launch: probe backend health; if absent, start
  `uvicorn backend.main:app --port 8000` as a subprocess from the
  repository root and wait for health before loading the UI.
- If the frontend dev server is not reachable, show an instructions page
  instead of a blank window.
- On close: terminate the backend subprocess **only if this shell
  started it**. Not packaged in v0.1 (decision D12).

## Data flow (typical)

1. User creates a project → `POST /api/projects` → row in SQLite.
2. User uploads an STL → backend parses it, stores the file under
   `data/uploads/`, stores statistics, returns them; frontend fetches
   mesh data and renders the preview.
3. User defines a material → validated units (allowlist, D9), stored as
   version 1; edits append versions (D10).
4. User uploads environment CSV → every row validated; series + summary
   stored, or row-level errors returned and nothing stored.
5. User runs the bar benchmark / Monte Carlo → computed synchronously
   (both are fast at v0.1 scale), inputs + outputs persisted as a result
   row, returned for display.
6. Results list reads persisted rows — traceable to project, material
   version and seed where applicable.

## Cross-cutting concerns

- **Validation at the boundary:** Pydantic schemas for JSON, explicit
  validators for files (STL structure, CSV rows, unit allowlist,
  positive solver inputs, bounded Monte Carlo sample counts).
- **Determinism:** Monte Carlo is seeded and the seed is stored (D11);
  sample-data generation is deterministic.
- **Errors:** descriptive messages, no stack traces or server paths in
  responses (SYS-08).
- **Security posture:** local, single-user, no authentication; bind to
  localhost. No user expression is ever evaluated (D6). Uploads are
  treated as untrusted data: size-bounded, parsed defensively, stored
  outside the code tree.
- **Safety scope:** benign polymers/silicone/epoxy/thermoplastics only;
  see README "Safety boundary". Nothing in the architecture anticipates
  excluded material classes.

## Deliberate simplifications (v0.1)

SQLite instead of a server database (D3); `create_all` instead of
migrations (D8); synchronous solves instead of a job queue; STEP
metadata-only (D2); no meshing kernel (D4). Each has a recorded trigger
for revisiting in `docs/decision_log.md`.

See also: `database_schema.md`, `api_contract.md` in this directory.
