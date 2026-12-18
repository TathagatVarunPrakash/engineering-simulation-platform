# PyInstaller spec: single-file executable for the Engineering Simulation
# Platform. Build (from the repo root, after `npm run build` in apps/web):
#   pyinstaller packaging/EngineeringSimulationPlatform.spec --noconfirm
# Output: dist/EngineeringSimulationPlatform[.exe]
#
# console=True on purpose: the console window is the app's on/off switch
# and its error surface. A windowed build that fails silently (port busy,
# data dir unwritable) is much harder for a non-developer to diagnose.
# Closing the console or Ctrl+C stops the server cleanly.
import os

from PyInstaller.utils.hooks import collect_submodules

REPO_ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
FRONTEND_DIST = os.path.join(REPO_ROOT, "apps", "web", "dist")
SAMPLE_DATA = os.path.join(REPO_ROOT, "sample_data")

if not os.path.isfile(os.path.join(FRONTEND_DIST, "index.html")):
    raise SystemExit(
        "Frontend not built: run `npm ci && npm run build` in apps/web first "
        f"(expected {FRONTEND_DIST}/index.html)")

datas = [
    (FRONTEND_DIST, "frontend_dist"),
    (SAMPLE_DATA, "sample_data"),
]

hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("fastapi")
    + collect_submodules("starlette")
    + collect_submodules("sqlalchemy.dialects.sqlite")
    + [
        "backend.main",
        "backend.config",
        "multipart",          # python-multipart (uploads)
    ]
)

# Keep the onefile download sane: none of these are used by the app.
excludes = [
    "tkinter", "matplotlib", "PySide6", "PyQt5", "PyQt6",
    "pytest", "IPython", "jupyter", "notebook", "PIL.ImageQt",
    "scipy", "pandas", "sklearn",
]

a = Analysis(
    [os.path.join(REPO_ROOT, "packaging", "launcher.py")],
    pathex=[REPO_ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="EngineeringSimulationPlatform",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX-packed exes trigger more antivirus false positives
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
