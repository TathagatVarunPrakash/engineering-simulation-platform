# API Contract (v0.1, as implemented)

Base: `http://127.0.0.1:8000`. Errors: `{"error": {"status_code", "message", "detail"}}`.
Interactive docs at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health`, `/api/health` | `{status, service, version}` |
| POST/GET | `/api/projects` | create / list projects |
| GET/PATCH/DELETE | `/api/projects/{id}` | project detail / update / delete |
| POST | `/api/projects/{id}/duplicate` | deep-copy project (files copied, assignments remapped) |
| GET | `/api/projects/{id}/export` | JSON manifest + sha256 `file_checksums` |
| POST/GET | `/api/projects/{id}/geometry` | upload STL/STEP (multipart, `unit` mm\|cm\|m\|in required) / list |
| GET/DELETE | `/api/geometry/{id}` | geometry metadata / delete |
| GET | `/api/geometry/{id}/file` | original uploaded bytes |
| POST/GET | `/api/materials` | create (with v1 properties) / list |
| GET | `/api/materials/{id}` | material + latest version |
| POST/GET | `/api/materials/{id}/versions` | new version (old preserved) / list versions |
| GET | `/api/materials/{id}/versions/{uuid-or-number}` | specific version |
| POST/GET | `/api/projects/{id}/assignments` | assign material version to geometry / list |
| DELETE | `/api/projects/{id}/assignments/{assignment_id}` | remove assignment |
| POST/GET | `/api/projects/{id}/environment` | import env CSV (validated, raw preserved) / list |
| GET | `/api/environment/{id}`, `/api/environment/{id}/raw` | dataset summary / raw CSV |
| POST | `/api/uncertainty/run` | seeded Monte Carlo (normal/uniform/lognormal; sum\|product\|identity) |
| GET | `/api/uncertainty/runs` | stored uncertainty runs |
| POST | `/api/benchmark/bar` | 1D linear-elastic bar FEM vs analytical (optional taper) |
| GET | `/api/projects/{id}/runs` | stored analysis runs with provenance |

Geometry metadata includes triangle count, bounding box (declared unit + mm),
watertight flag, degenerate count and warnings for STL; header, entity counts,
cartesian-point bounding box and `preview_status: "not_generated"` for STEP.
Material property units are required and validated against an allowlist with
per-property dimension checks. Environmental CSV columns:
`timestamp,temperature,temperature_unit,relative_humidity,humidity_unit`
(optional `pressure,pressure_unit`); invalid rows reject the whole import.
