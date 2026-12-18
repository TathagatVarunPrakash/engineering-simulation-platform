#!/usr/bin/env python3
"""PySide6 desktop shell (stub) for the Engineering Simulation Platform.

What it does, and nothing more:

1. Probes the backend health endpoint (http://127.0.0.1:8000/health).
2. If the backend is not running, starts it as a subprocess
   (``uvicorn backend.main:app --port 8000``) from the repository
   root and waits for it to become healthy.
3. Opens a window hosting the web UI (http://127.0.0.1:5173, the Vite
   dev server) in a QWebEngineView. If the frontend is not reachable,
   shows an instructions page instead of a blank window.
4. On close, terminates the backend subprocess -- but only if this shell
   started it. A backend that was already running is left alone.

There is no separate desktop UI and no packaging yet: this is a launcher
for the existing web app. See README.md in this directory.

Environment overrides:
    ESP_BACKEND_URL   default http://127.0.0.1:8000
    ESP_FRONTEND_URL  default http://127.0.0.1:5173
    ESP_PYTHON        python executable for the backend subprocess
                      (default: the interpreter running this shell)
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_URL = os.environ.get("ESP_BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
FRONTEND_URL = os.environ.get("ESP_FRONTEND_URL", "http://127.0.0.1:5173").rstrip("/")
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_START_TIMEOUT_S = 30.0


def _reachable(url: str, timeout: float = 1.5) -> bool:
    """True if an HTTP GET to `url` gets any response (even an error code)."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return 200 <= response.status < 500
    except urllib.error.HTTPError:
        return True  # server answered; it is up
    except (urllib.error.URLError, OSError, ValueError):
        return False


def backend_healthy() -> bool:
    return _reachable(f"{BACKEND_URL}/health")


def start_backend() -> subprocess.Popen:
    """Start uvicorn from the repo root; caller owns the process."""
    python = os.environ.get("ESP_PYTHON", sys.executable)
    # Port follows BACKEND_URL's explicit port if present, else 8000.
    port = "8000"
    host_part = BACKEND_URL.split("://", 1)[-1]
    if ":" in host_part:
        candidate = host_part.rsplit(":", 1)[-1].split("/", 1)[0]
        if candidate.isdigit():
            port = candidate
    return subprocess.Popen(
        [python, "-m", "uvicorn", "backend.main:app",
         "--host", "127.0.0.1", "--port", port],
        cwd=str(REPO_ROOT),
    )


def wait_for_backend(proc: subprocess.Popen | None,
                     timeout: float = BACKEND_START_TIMEOUT_S) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if backend_healthy():
            return True
        if proc is not None and proc.poll() is not None:
            return False  # backend exited during startup
        time.sleep(0.25)
    return backend_healthy()


INSTRUCTIONS_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Engineering Simulation Platform</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 3rem; line-height: 1.55;
         color: #1a1a1a; max-width: 44rem; }}
  code, pre {{ background: #f0f0f0; border-radius: 4px; }}
  code {{ padding: 0.1em 0.35em; }}
  pre {{ padding: 1rem; overflow-x: auto; }}
</style></head><body>
<h1>Frontend not reachable</h1>
<p>{status_line}</p>
<p>The desktop shell hosts the web UI; it does not bundle a built copy yet.
Start the frontend dev server from the repository root, then relaunch
this shell (or just open <code>{frontend_url}</code> in a browser):</p>
<pre>cd apps/web
npm install
npm run dev</pre>
<p>Backend expected at <code>{backend_url}</code>
(health check: <code>{backend_url}/health</code>). If the backend is not
running, this shell starts it automatically on launch; to run it
manually:</p>
<pre>uvicorn backend.main:app --reload --port 8000</pre>
</body></html>
"""


def main() -> int:
    try:
        from PySide6.QtCore import QUrl
        from PySide6.QtWidgets import QApplication, QLabel, QMainWindow
    except ImportError:
        print(
            "PySide6 is not installed. Install the desktop dependencies:\n"
            "  pip install -r apps/desktop/requirements-desktop.txt",
            file=sys.stderr,
        )
        return 1

    backend_proc: subprocess.Popen | None = None
    if backend_healthy():
        print(f"Backend already running at {BACKEND_URL}; leaving it alone.")
        backend_ok = True
    else:
        print(f"Starting backend from {REPO_ROOT} ...")
        try:
            backend_proc = start_backend()
        except OSError as exc:
            print(f"Could not start backend: {exc}", file=sys.stderr)
            backend_proc = None
        backend_ok = wait_for_backend(backend_proc)
        print("Backend healthy." if backend_ok
              else "Backend did not become healthy; see its output above.")

    frontend_ok = _reachable(FRONTEND_URL)

    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle("Engineering Simulation Platform")
    window.resize(1280, 860)

    try:
        from PySide6.QtWebEngineWidgets import QWebEngineView
    except ImportError:
        QWebEngineView = None  # type: ignore[assignment]

    if QWebEngineView is not None:
        view = QWebEngineView(window)
        if frontend_ok:
            view.setUrl(QUrl(FRONTEND_URL))
        else:
            status = (
                "The backend is running, but the frontend dev server "
                f"at {FRONTEND_URL} did not answer."
                if backend_ok else
                "Neither the frontend dev server "
                f"({FRONTEND_URL}) nor the backend ({BACKEND_URL}) "
                "could be reached."
            )
            view.setHtml(INSTRUCTIONS_HTML.format(
                status_line=status,
                frontend_url=FRONTEND_URL,
                backend_url=BACKEND_URL,
            ))
        window.setCentralWidget(view)
    else:
        # QtWebEngine unavailable in this PySide6 build: degrade gracefully.
        label = QLabel(
            "QtWebEngine is not available in this PySide6 installation.\n\n"
            f"Open the web UI in a browser instead:\n{FRONTEND_URL}\n\n"
            "Start it with:  cd apps/web && npm install && npm run dev"
        )
        label.setWordWrap(True)
        label.setMargin(32)
        window.setCentralWidget(label)

    def shutdown() -> None:
        """Terminate only a backend this shell started."""
        if backend_proc is not None and backend_proc.poll() is None:
            print("Stopping backend started by this shell ...")
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
                backend_proc.wait(timeout=5)

    app.aboutToQuit.connect(shutdown)
    window.show()
    try:
        return app.exec()
    finally:
        shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
