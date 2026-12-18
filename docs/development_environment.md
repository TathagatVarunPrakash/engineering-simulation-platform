# Development Environment

Template — fill in the "This machine" column for each development
machine, or copy this file per machine (e.g. `development_environment.<name>.md`,
kept out of git if it contains personal paths).

## Required tooling

| Tool | Minimum | Used for | This machine |
|---|---|---|---|
| Python | 3.11 | backend, scripts, desktop stub | |
| pip / venv | bundled with Python | backend dependencies | |
| Node.js | 18 | frontend toolchain | |
| npm | bundled with Node | frontend dependencies | |
| Git | any recent | version control | |
| PySide6 | see `apps/desktop/requirements-desktop.txt` | desktop stub only | |

## Setup (from a clean clone)

Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd apps/web && npm install && cd ../..
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd apps\web; npm install; cd ..\..
```

Desktop stub (optional):

```bash
pip install -r apps/desktop/requirements-desktop.txt
```

## Run

| Process | Command | URL |
|---|---|---|
| Backend | `uvicorn backend.main:app --reload --port 8000` | http://127.0.0.1:8000 (`/docs` for API docs) |
| Frontend | `cd apps/web && npm run dev` | http://localhost:5173 |
| Desktop stub | `python apps/desktop/main.py` | window hosting the frontend |

## Test / check

```bash
pytest                     # backend suite (repo root, venv active)
cd apps/web && npm run build   # frontend type-check + production build
python -m py_compile apps/desktop/main.py
python scripts/generate_sample_data.py   # regenerate sample data (deterministic)
```

## Configuration

Copy `.env.example` to `.env` (backend) and/or `apps/web/.env.local`
(frontend) as needed:

- `ESP_DATA_DIR` — data directory (SQLite DB + uploads), default `data/`.
- `VITE_API_BASE` — backend base URL for the frontend,
  default `http://127.0.0.1:8000`.

Never commit a real `.env`.

## Machine notes (fill in)

- OS / version:
- Python version (`python --version`):
- Node version (`node --version`):
- Editor / IDE:
- Known quirks (proxy, antivirus locking `node_modules`, PowerShell
  execution policy, Qt platform plugins, …):

## Troubleshooting

- **Port already in use (8000/5173):** another backend/frontend instance
  is running — stop it, or change the port (`uvicorn … --port 8001` plus
  matching `VITE_API_BASE`; `npm run dev -- --port 5174`).
- **Frontend loads but API calls fail:** backend not running, or
  `VITE_API_BASE` pointing elsewhere; check `http://127.0.0.1:8000/health`.
- **Stale database after schema changes (v0.1, no migrations):** stop the
  backend and delete `data/` — this destroys local projects; export
  anything needed first. See decision D8.
- **PowerShell refuses venv activation:** `Set-ExecutionPolicy -Scope
  Process RemoteSigned`, or invoke `.venv\Scripts\python.exe` directly.
- **Desktop stub shows instructions page:** frontend dev server is not
  running; start it (`npm run dev`) and relaunch, or use the browser UI.
