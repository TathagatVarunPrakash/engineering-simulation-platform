# Software Requirements Specification — Engineering Simulation Platform v0.1

## 1. Purpose and scope

The Engineering Simulation Platform organises benign polymer/materials
simulation work for a single user on a local machine: projects, geometry
files, versioned material properties, laboratory environment data, a
verified 1D analysis benchmark, seeded Monte Carlo uncertainty studies,
and persisted results, presented through a web UI (and a desktop shell
hosting that UI).

**In scope (v0.1):** the requirements below.

**Out of scope (v0.1):** any material outside the benign list above,
and any model or parameter for such materials; any prediction of how
or when a component breaks; general 2D/3D FEA;
STEP tessellation; multi-user accounts and hosted deployment;
safety-critical or regulatory use. See README "Safety boundary" and
`docs/decision_log.md`.

Conventions: **shall** = required for v0.1 acceptance; **should** =
expected, may slip with a recorded reason. Requirement IDs are stable and
are referenced from tests and the verification plan.

## 2. Project management (PRJ)

- **PRJ-01** The system shall create a project with a non-empty name and
  optional description, and shall reject an empty/whitespace-only name.
- **PRJ-02** The system shall list projects, newest first, with creation
  timestamps.
- **PRJ-03** The system shall retrieve a single project by ID and return
  a clear not-found error for unknown IDs.
- **PRJ-04** Geometry, materials, environment datasets, analyses and
  results shall each belong to exactly one project.
- **PRJ-05** The system should allow deleting a project and its owned
  records/files.

## 3. Geometry (GEO)

- **GEO-01** The system shall accept STL uploads (ASCII and binary) and
  parse them with a real parser — no placeholder geometry.
- **GEO-02** For each STL the system shall compute and store: triangle
  count, axis-aligned bounding box, surface area, signed volume, and
  watertight/manifold status from edge incidence.
- **GEO-03** The system shall reject malformed STL files with a
  descriptive error and shall not store a partial record.
- **GEO-04** The web UI shall render the parsed STL mesh in a 3D preview
  (Three.js) with orbit controls, scaled to fit the bounding box.
- **GEO-05** The system shall accept STEP (`.step`/`.stp`) uploads,
  store the file, and extract available header metadata (name, schema,
  originating system, timestamp).
- **GEO-06** The system shall not generate a STEP preview mesh in v0.1,
  and the UI shall state this plainly rather than showing a substitute
  mesh.
- **GEO-07** The system should record the declared length unit of an
  upload (default millimetres for STL, which is unitless by format).

## 4. Materials (MAT)

- **MAT-01** The system shall store material records with a name,
  category (e.g. epoxy, silicone, thermoplastic) and a source note.
- **MAT-02** Each property shall be stored as value + unit + optional
  note; the unit shall be validated against a fixed allowlist and
  unknown units rejected (see decision D9).
- **MAT-03** Materials shall be versioned: an edit shall create a new
  version; prior versions shall remain retrievable unchanged.
- **MAT-04** Results and analyses shall reference the exact material
  version used, where a material is involved.
- **MAT-05** The system should ship illustrative example materials
  (epoxy, silicone) clearly labelled as example values, not design data.

## 5. Environment data (ENV)

- **ENV-01** The system shall accept environment CSV uploads with
  required columns for timestamp, temperature (°C) and relative
  humidity (%).
- **ENV-02** The system shall validate every row: parseable timestamp,
  numeric temperature within a plausible laboratory range, humidity
  within 0–100 %. Invalid rows shall be reported with row numbers.
- **ENV-03** The system shall store the validated series against the
  project and return summary statistics (count, time span, min/mean/max
  per channel).
- **ENV-04** The system should reject a file with zero valid rows rather
  than storing an empty dataset.
- **ENV-05** The UI should plot or tabulate the uploaded series.

## 6. Analysis benchmark (ANA)

- **ANA-01** The system shall provide a 1D bar finite-element solver for
  axial end load with uniform cross-section.
- **ANA-02** The system shall provide the tapered-bar variant (linearly
  varying cross-section) as the convergence benchmark.
- **ANA-03** Each run shall report the numerical tip displacement, the
  analytical tip displacement, and the relative error.
- **ANA-04** Inputs (length, areas, Young's modulus, load, element
  count) shall be validated as positive / in-range before solving.
- **ANA-05** The solver shall be verified against the analytical
  solutions within the tolerances in
  `docs/validation/verification_plan.md`.
- **ANA-06** The UI shall present the benchmark as a verification
  exercise, not as a general structural-analysis capability.

## 7. Uncertainty / Monte Carlo (UNC)

- **UNC-01** The system shall run Monte Carlo studies over named input
  distributions (at minimum normal and uniform) using only the safe
  model forms `sum`, `product`, `identity`. User expressions shall never
  be evaluated.
- **UNC-02** Every run shall accept and store an explicit integer seed;
  identical inputs and seed shall reproduce identical outputs.
- **UNC-03** Each run shall report sample count, mean, standard
  deviation and selected percentiles (at least 5/50/95).
- **UNC-04** Sample count shall be bounded to a sane range to protect
  the local server from accidental overload.
- **UNC-05** Monte Carlo statistics shall be verified against analytical
  moments for the supported model forms within stated tolerances.

## 8. Results and traceability (RES)

- **RES-01** Analysis and Monte Carlo runs shall be persisted with their
  full inputs, outputs, project reference and timestamp.
- **RES-02** The system shall list results per project, newest first,
  and retrieve an individual result by ID.
- **RES-03** A stored result shall remain interpretable after later
  edits to materials or geometry (versioned references, copied inputs).

## 9. System / non-functional (SYS)

- **SYS-01** The backend shall be FastAPI + SQLAlchemy over SQLite,
  runnable with a single `uvicorn` command after
  `pip install -r requirements.txt`.
- **SYS-02** The frontend shall be React + TypeScript + Vite, runnable
  with `npm install && npm run dev`, served on port 5173 by default.
- **SYS-03** The backend shall expose a health endpoint suitable for the
  desktop shell and for manual checks.
- **SYS-04** Runtime data (database, uploads) shall live outside git,
  under `data/` or `ESP_DATA_DIR`.
- **SYS-05** A PySide6 desktop stub shall start the backend if needed,
  host the web UI, and shut down cleanly, terminating only a backend it
  started itself.
- **SYS-06** The system shall ship benign sample data (geometry,
  environment, materials) sufficient for the README demo workflow, plus
  a deterministic generator script for it.
- **SYS-07** Backend behaviour shall be covered by an automated test
  suite runnable with `pytest`; the frontend shall type-check and build
  with `npm run build`.
- **SYS-08** Error responses shall be descriptive and shall not leak
  stack traces or filesystem paths to the client.

## 10. Limitations (v0.1)

- Single user, local machine only; no authentication. Do not expose the
  backend to untrusted networks.
- SQLite concurrency: suitable for one user; simultaneous heavy writes
  may contend.
- STL is unitless; millimetres are assumed unless declared otherwise.
  Very large meshes are bounded by upload-size and browser limits.
- STEP files are stored with metadata only — no geometry is extracted,
  measured or previewed.
- The 1D bar is a verification benchmark with linear-elastic, small-
  displacement assumptions; it is not a design tool.
- Monte Carlo supports only the three fixed model forms and independent
  inputs; correlated inputs are not modelled.
- Material example values are illustrative. No result from this system
  is a substitute for measured data, standards, or professional review.
