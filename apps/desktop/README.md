# Desktop Shell (Stub)

A thin PySide6 launcher for the Engineering Simulation Platform. It is
**not a separate desktop application and is not packaged** — no
installer, no bundled frontend build, no auto-update. It exists to prove
the launch lifecycle (start backend → wait for health → host the web UI
→ clean shutdown) while the web UI is the one real interface.

## What it does

1. Probes `http://127.0.0.1:8000/health`.
2. If the backend is not running, starts it as a subprocess
   (`python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`)
   from the repository root and waits up to 30 s for health.
3. Opens a window with a `QWebEngineView` pointed at the frontend dev
   server, `http://127.0.0.1:5173`. If the frontend is not reachable, it
   shows an instructions page instead of a blank window. If QtWebEngine
   is unavailable in the installed PySide6 build, it shows a fallback
   message with the URL to open in a browser.
4. On close, terminates the backend subprocess **only if this shell
   started it**. A backend that was already running is left untouched.

## Run it

Prerequisites: backend dependencies installed (`pip install -r
requirements.txt` from the repo root, venv active) and the frontend dev
server running.

```bash
# terminal 1 — frontend
cd apps/web
npm install
npm run dev

# terminal 2 — desktop shell (repo root, venv active)
pip install -r apps/desktop/requirements-desktop.txt
python apps/desktop/main.py
```

You do not need to start the backend yourself — the shell does it. If
you already have `uvicorn backend.main:app --reload --port 8000`
running for development, the shell detects it and leaves it alone
(including on exit, so `--reload` keeps working).

Windows PowerShell is the same, with `.venv\Scripts\Activate.ps1` first
(see the root README).

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ESP_BACKEND_URL` | `http://127.0.0.1:8000` | Backend base URL; health is probed at `<url>/health`, and its port is used when starting uvicorn. |
| `ESP_FRONTEND_URL` | `http://127.0.0.1:5173` | URL loaded in the web view. Point this at a served production build later, if desired. |
| `ESP_PYTHON` | current interpreter | Python executable used to start the backend subprocess. |

## Limitations / not yet done

- **Not packaged:** run from source with Python + PySide6 installed.
  PyInstaller (or similar) packaging, icons and installers are deferred
  until the web UI stabilises.
- The frontend must be served separately (`npm run dev`); the shell does
  not serve `apps/web/dist` yet. Serving the built frontend from the
  backend, then pointing `ESP_FRONTEND_URL` at it, is the likely next
  step before packaging.
- Backend stdout/stderr goes to the terminal the shell was launched
  from; there is no in-window log view.
- Single window, no menus, no native file dialogs — uploads happen in
  the web UI exactly as in a browser.

## Check

```bash
python -m py_compile apps/desktop/main.py
```
