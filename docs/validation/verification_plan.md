# Verification Plan — v0.1

Verification asks: *does the code compute what the mathematics says?*
(Validation against physical experiment is separate — see
`experimental_validation.md`.) Every check below is automated in the
backend test suite (`pytest`) unless marked manual. Requirement IDs refer
to `docs/requirements/software_requirements_specification.md`.

## 1. 1D bar benchmark vs analytical solution (ANA-01..05)

Model: axial bar, length `L`, Young's modulus `E`, end load `P`, linear
elements, fixed at `x = 0`.

### Uniform bar

- Analytical tip displacement: `u = P·L / (E·A)`.
- Linear elements represent this exactly, so for any element count the
  numerical result shall match the analytical value to relative error
  **< 1e-9** (floating-point noise only). This checks assembly, boundary
  conditions, solve and unit handling — not convergence.

### Tapered bar (the real convergence test, decision D7)

- Area varies linearly from `A1` at `x = 0` to `A2` at `x = L`.
- Analytical tip displacement:
  `u = (P·L / E) · ln(A1/A2) / (A1 − A2)` for `A1 ≠ A2`
  (limit `P·L/(E·A)` as `A2 → A1`).
- Checks:
  - relative error decreases monotonically as element count increases
    (e.g. 1, 2, 4, 8, 16, 32, 64 elements);
  - observed convergence is approximately second-order in element size
    for the tip displacement (error ratio ≈ 4 per halving, within a
    generous band, e.g. 3–5×, once in the asymptotic regime);
  - at a reference refinement (e.g. 64 elements, `A1/A2 = 2`) relative
    error **< 1e-4**;
  - swapping to `A1 = A2` reproduces the uniform result (continuity).
- Input validation: non-positive `L`, `E`, areas or element count, and
  absurd element counts, are rejected before solving (ANA-04).

### Tolerances summary

| Case | Criterion |
|---|---|
| Uniform bar, any mesh | rel. error < 1e-9 |
| Tapered bar, monotone refinement | error strictly decreases |
| Tapered bar, 64 elements, A1/A2 = 2 | rel. error < 1e-4 |
| Tapered → uniform limit | matches uniform within 1e-9 |

## 2. Monte Carlo vs analytical moments (UNC-01..05)

Seeded runs (fixed seed in tests) compared with closed-form moments.
Because sampling error scales as `σ/√N`, tolerances are set from the
standard error at the chosen `N`, not as fixed percentages — a test that
fails one run in twenty by chance is a broken test.

- **Identity, normal input** `X ~ N(μ, σ²)`: sample mean within
  ±5·σ/√N of μ; sample std within ±5·σ/√(2N) of σ.
- **Sum of independent normals:** mean = Σμᵢ, variance = Σσᵢ²; same
  standard-error-scaled bands.
- **Product of independent inputs:** mean = Πμᵢ;
  variance = Π(σᵢ² + μᵢ²) − Πμᵢ²; bands scaled likewise (use modest
  coefficients of variation so the normal approximation for the sample
  mean is sound).
- **Uniform input** `U(a, b)`: mean (a+b)/2, variance (b−a)²/12.
- **Percentiles:** for identity/normal, the 5/50/95 percentiles within a
  few standard errors of μ + z·σ for z = −1.645, 0, +1.645.
- **Reproducibility:** identical inputs + seed ⇒ bit-identical summary
  statistics; different seed ⇒ (almost surely) different statistics
  (UNC-02).
- **Guards:** unknown model form, `identity` with ≠1 input, invalid
  distribution parameters (σ ≤ 0, low ≥ high), and out-of-bound sample
  counts are rejected. No expression input exists to test — by design
  (D6).

## 3. STL parser checks (GEO-01..04)

- **Sample specimen:** parsing
  `sample_data/cad/polymer_tensile_specimen.stl` yields the generator's
  reported triangle count, bounding box 100 × 20 × 3 mm (within 1e-6),
  positive signed volume consistent with the profile area × thickness,
  and `is_watertight = true`.
- **Known-shape fixtures:** a unit cube (12 triangles) gives volume 1,
  surface area 6, watertight; a tetrahedron gives its closed-form volume.
- **ASCII vs binary:** the same mesh encoded both ways parses to the
  same statistics.
- **Malformed inputs:** truncated binary file, ASCII file with a missing
  facet, empty file, and a non-STL file are each rejected with a
  descriptive error and no stored record (GEO-03).
- **Open mesh:** a cube missing one face reports `is_watertight = false`
  (edge-incidence check actually fires).

## 4. STEP metadata (GEO-05/06)

- A minimal STEP header fixture yields the expected name/schema/origin
  fields; a header missing optional fields yields nulls, not an error.
- Mesh endpoint for a STEP geometry refuses with the documented error;
  no preview data is fabricated.

## 5. Materials and units (MAT-01..04)

- Valid property sets are accepted and round-trip exactly (value + unit).
- Unknown/typo units (`Mpa`, `furlongs`, empty) are rejected with the
  property named in the error.
- Editing creates version 2; version 1 remains byte-identical;
  a result referencing version 1 still resolves to version 1 values.

## 6. Environment CSV (ENV-01..04)

- The shipped 48-row sample is accepted; summary statistics match
  independently computed values.
- Missing column, non-numeric cell, humidity > 100 %, unparseable
  timestamp: each rejected with the offending row number(s), nothing
  stored.
- Header-only file (zero data rows) is rejected (ENV-04).

## 7. API and persistence (PRJ/RES/SYS)

- Project create/list/get/delete round-trip; empty name rejected;
  unknown ID → 404.
- Bar and Monte Carlo runs persist and are listed per project with
  inputs intact, including the Monte Carlo seed.
- Health endpoint returns `{"status": "ok"}`.

## 8. Frontend and desktop (manual / build checks)

- `npm run build` passes (type-check + bundle) — SYS-07.
- Manual demo: README workflow `Polymer_Benchmark_01` end to end,
  including rotating the STL preview and the STEP no-preview message.
- Desktop stub: `python -m py_compile apps/desktop/main.py` passes;
  manual launch starts the backend when absent, loads the UI, and
  closing the window terminates only a self-started backend (SYS-05).

## 9. Acceptance

v0.1 verification passes when: the full `pytest` suite is green, the
frontend builds, and the manual demo workflow behaves as documented.
Numerical criteria above are the contract — if a tolerance ever needs
loosening, record why in `docs/decision_log.md` rather than quietly
editing the test.
