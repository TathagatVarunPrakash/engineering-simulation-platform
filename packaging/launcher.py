"""Single-entry launcher for the packaged Engineering Simulation Platform.

This is the PyInstaller entry point (see EngineeringSimulationPlatform.spec).
It starts the FastAPI backend on localhost, serves the built frontend
same-origin, and opens the user's default browser. The browser is the
default shell on purpose: it is far more stable than embedding a Qt
WebEngine window, needs no extra runtime, and the UI is identical.

Data (SQLite DB, uploaded originals, logs) lives in a per-user directory,
never next to the executable (which may be in a read-only folder):
  Windows: %LOCALAPPDATA%\\EngineeringSimulationPlatform
  macOS:   ~/Library/Application Support/EngineeringSimulationPlatform
  Linux:   ~/.local/share/engineering-simulation-platform

Usage:
  EngineeringSimulationPlatform.exe [--no-browser] [--port N]
                                    [--host 127.0.0.1] [--data-dir PATH]
Close the console window or press Ctrl+C to stop.
"""
from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

# When run from source (python packaging/launcher.py) the repo root is not
# on sys.path; when frozen, PyInstaller puts the bundle there. Support both.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from backend.config import default_user_data_dir  # noqa: E402
from backend.main import create_app  # noqa: E402

DEFAULT_PORT = 8765
PORT_TRIES = 20  # 8765..8784, then an OS-assigned free port


def pick_port(host: str, preferred: int) -> int:
    """First free port at/after `preferred`, else an OS-assigned one."""
    for port in range(preferred, preferred + PORT_TRIES):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, port))
            except OSError:
                continue
            return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def wait_until_healthy(url: str, timeout: float = 30.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url + "/health", timeout=2) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def setup_logging(data_dir: Path) -> Path:
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "app.log"
    handler = logging.FileHandler(log_file, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.getLogger().addHandler(handler)
    logging.getLogger().setLevel(logging.INFO)
    return log_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="EngineeringSimulationPlatform")
    parser.add_argument("--no-browser", action="store_true",
                        help="do not open a browser window (testing/headless)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help=f"preferred port (default {DEFAULT_PORT}; "
                             "falls back to the next free port)")
    parser.add_argument("--host", default="127.0.0.1",
                        help="bind address (default 127.0.0.1, this PC only)")
    parser.add_argument("--data-dir", default=None,
                        help="data directory (default: per-user app data)")
    args = parser.parse_args(argv)

    data_dir = Path(args.data_dir).expanduser() if args.data_dir else default_user_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("ESP_DATA_DIR", str(data_dir))
    log_file = setup_logging(data_dir)

    port = pick_port(args.host, args.port)
    url = f"http://{args.host}:{port}"

    import uvicorn  # deferred: keeps --help fast and import errors readable

    app = create_app(data_dir=str(data_dir))
    config = uvicorn.Config(app, host=args.host, port=port,
                            log_level="warning", access_log=False)
    server = uvicorn.Server(config)

    print("=" * 64)
    print("  Engineering Simulation Platform")
    print(f"  Open in your browser:  {url}")
    print(f"  Your data folder:      {data_dir}")
    print(f"  Log file:              {log_file}")
    print("  Press Ctrl+C (or close this window) to stop.")
    print("=" * 64, flush=True)
    logging.getLogger("launcher").info("starting on %s data_dir=%s", url, data_dir)

    if not args.no_browser:
        def _open_browser() -> None:
            if wait_until_healthy(url):
                webbrowser.open(url)
            else:
                print(f"  Server did not answer yet; open {url} manually.",
                      flush=True)

        threading.Thread(target=_open_browser, daemon=True).start()

    try:
        server.run()
    except KeyboardInterrupt:
        pass
    finally:
        logging.getLogger("launcher").info("stopped")
        print("Stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
