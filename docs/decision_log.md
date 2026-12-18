# Decision Log

Short records of significant v0.1 decisions, including where this
implementation deliberately improves on, or simplifies, the original
manual / plan. Newest decisions are appended at the end; superseded
decisions are marked, not deleted.

## D1. STL-first, with a real parser

**Decision:** STL is the first-class geometry format in v0.1, parsed for
real (ASCII and binary): triangle count, bounding box, surface area,
signed volume, watertight/manifold edge checks, and a Three.js preview
built from the parsed mesh.

**Why:** STL is simple, ubiquitous (every CAD tool and slicer exports it),
and parseable with the standard library alone. A real parser means the
numbers in the UI are measured from the file the user uploaded, not
placeholders — which is what makes the geometry step trustworthy as the
entry point of the workflow. The shipped sample specimen
(`sample_data/cad/polymer_tensile_specimen.stl`) exercises exactly this
path and is verified watertight by its generator.

## D2. STEP is metadata-only in v0.1 (no OpenCascade yet)

**Decision:** `.step` / `.stp` uploads are stored and their header
metadata (file name, schema, originating system, timestamp where present)
is extracted and displayed. No tessellation, no preview mesh is generated.

**Why:** Real STEP support needs a CAD kernel — in practice
pythonocc-core / OpenCascade. That brings (a) **install weight**: hundreds
of MB of native binaries, typically via conda rather than pip, which
breaks the simple `pip install -r requirements.txt` quickstart;
(b) **licensing** review for redistributing kernel binaries; and
(c) **platform** fragility: wheels/conda builds vary across
Linux/macOS/Windows and Python versions, a common source of "works on my
machine" breakage. Metadata-only handling keeps STEP files inside the
project record (traceability) without pretending to analyse them, and
leaves the door open to add a kernel later behind the same API. The UI
must say plainly that no preview is generated — never show a fake mesh.

## D3. SQLite first

**Decision:** SQLAlchemy over a local SQLite file under `data/`
(`ESP_DATA_DIR`).

**Why:** v0.1 is a single-user, local-first tool. SQLite needs no server,
no credentials and no setup; the whole project state is one file that can
be backed up or deleted to reset. SQLAlchemy keeps the door open to
PostgreSQL later without rewriting models. Concurrency limits are
acceptable at this scale and are documented as a limitation.

## D4. No Gmsh / no general meshing yet

**Decision:** No Gmsh, no 2D/3D meshing, no general FEM in v0.1. The only
solver is the 1D bar benchmark (D7).

**Why:** Same install-weight/platform argument as D2, plus scope: meshing
arbitrary geometry well is a project in itself. v0.1 proves the workflow
(project → geometry → material → environment → analysis → results) with a
solver whose correctness can be checked exactly.

## D5. Plain Three.js, not React Three Fiber

**Decision:** The geometry preview uses Three.js directly from a React
component (imperative scene setup in an effect, explicit disposal),
not `@react-three/fiber` / `drei`.

**Why:** The preview is one mesh with orbit controls — a small,
self-contained imperative scene. Plain Three.js means fewer dependencies,
no React-version coupling to the renderer, and full control over buffer
geometry built from the backend's parsed mesh. R3F earns its keep in
scene-graph-heavy apps; this is not one yet. Revisit if the viewer grows
multiple interactive objects, gizmos or annotations.

## D6. No evaluated expressions in Monte Carlo

**Decision:** Monte Carlo models are chosen from a fixed set of safe forms
— `sum`, `product`, `identity` — over named input distributions. There is
no expression parser and absolutely no `eval` of user input.

**Why:** Evaluating user-supplied expressions is a code-execution hole and
a correctness trap (units, precedence, silent NaNs). The three fixed forms
cover the v0.1 teaching/benchmark cases (additive and multiplicative
uncertainty propagation) and each has a known analytical mean/variance to
verify against (see `docs/validation/verification_plan.md`). A safe
expression language can be designed later if a real need appears.

## D7. Tapered bar benchmark for real convergence evidence

**Decision:** The 1D bar benchmark includes a tapered (linearly varying
cross-section) case alongside the uniform bar.

**Why:** A uniform bar under end load is solved *exactly* by linear
elements at any mesh density, so it can only check plumbing, not
convergence. The tapered bar has a closed-form analytical solution but is
*not* represented exactly by the discrete model, so refining the mesh
shows genuine, monotone error reduction — real verification evidence
rather than a tautology. Both cases are reported against their analytical
values in the UI and in tests.

## D8. `create_all` instead of Alembic in v0.1

**Decision:** Tables are created with SQLAlchemy `create_all` at startup;
no Alembic migrations in v0.1.

**Why:** The schema is still moving quickly and there is no deployed
database to preserve — deleting `data/` is an acceptable reset during
development. Alembic adds configuration, migration scripts and review
overhead that pays off once real user data exists. Trigger to revisit:
the first release whose database users are expected to keep across
upgrades. The schema is documented in
`docs/architecture/database_schema.md` so that future migrations have a
baseline.

## D9. Units allowlist, validated at the API boundary

**Decision:** Every material property carries a unit string that must be
on a fixed allowlist (length, mass, density, pressure/modulus, temperature
and dimensionless families). Unknown units are rejected with a 422-style
validation error; values are stored as given, with their unit — no silent
conversion.

**Why:** Unit mistakes are the classic silent-corruption trap in
engineering tools. An allowlist fails loudly on typos (`Mpa`, `N/mm^2`
vs `MPa`) and on nonsense, and storing value+unit verbatim keeps the
record faithful to the source. Conversion, if added later, must be
explicit and shown to the user, never hidden.

## D10. Versioned materials, immutable history

**Decision:** Editing a material creates a new version row; previous
versions remain readable and results reference the exact version used.

**Why:** Reproducibility: a stored result must mean the same thing next
month. Mutable material rows would silently rewrite history.

## D11. Seeded, deterministic Monte Carlo

**Decision:** Every Monte Carlo run takes an explicit integer seed
(defaulted, but stored with the result) and uses a dedicated RNG stream.

**Why:** Same inputs + same seed ⇒ identical outputs, which makes runs
reproducible, testable, and comparable. Unseeded randomness in an
engineering tool is a defect, not a feature.

## D12. Desktop as a thin PySide6 shell (stub)

**Decision:** `apps/desktop/` is a PySide6 window hosting the existing web
UI in `QWebEngineView`, starting the backend subprocess if it is not
already running. No separate desktop UI, no packaging in v0.1.

**Why:** One UI to build and test. The stub proves the launch/health/
shutdown lifecycle; installers (PyInstaller etc.) wait until the web UI
stabilises. See `apps/desktop/README.md`.

## D13. Packaged executable: PyInstaller onefile + browser shell

**Decision:** Ship a single-file executable built by PyInstaller
(`packaging/launcher.py` + `packaging/EngineeringSimulationPlatform.spec`).
The launcher runs the backend on 127.0.0.1 (port 8765, next free port as
fallback), serves the built frontend same-origin, opens the default
browser, and stores data in the per-user app-data directory. Console
window stays visible as the on/off switch and error surface. The
Windows `.exe` is built on a Windows GitHub Actions runner
(`.github/workflows/build-windows-exe.yml`) because PyInstaller cannot
cross-compile; the identical spec is built and smoke-tested on Linux.

**Why:** Browser shell over Qt WebEngine (D12): no extra runtime, most
stable rendering, identical UI. Onefile over onedir: one file to copy
and run, at the cost of a few seconds' unpacking on start. No UPX:
packed executables draw more antivirus false positives. The exe is
unsigned, so Windows SmartScreen warns once ("More info" → "Run
anyway"); code signing is deferred until there is a distribution need.
