# Database Schema — v0.1

SQLite via SQLAlchemy; tables created with `create_all` at startup
(decision D8 — no Alembic in v0.1). File contents (STL/STEP/CSV uploads)
live on disk under `data/uploads/`; the database stores metadata,
statistics and relative paths, never blobs.

Types below are logical; exact column types follow the SQLAlchemy models.
All tables have an integer primary key `id` and, where shown, UTC
timestamps.

## `projects`

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `name` | string, required | non-empty after trim (PRJ-01) |
| `description` | text, nullable | |
| `created_at` | datetime | |
| `updated_at` | datetime | |

## `geometries`

One row per uploaded geometry file, owned by a project (PRJ-04).

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `project_id` | FK → `projects.id` | |
| `filename` | string | original upload name |
| `stored_path` | string | path relative to data directory |
| `format` | string | `stl` or `step` |
| `declared_unit` | string | default `mm` (GEO-07) |
| `triangle_count` | integer, nullable | STL only |
| `bbox_min_x/y/z`, `bbox_max_x/y/z` | float, nullable | STL only, declared unit |
| `surface_area` | float, nullable | STL only |
| `signed_volume` | float, nullable | STL only; sign follows winding |
| `is_watertight` | boolean, nullable | STL only; every edge in exactly 2 triangles |
| `step_metadata` | JSON, nullable | STEP only: name/schema/origin/timestamp as found |
| `created_at` | datetime | |

STEP rows have null mesh statistics by design (GEO-06): no preview or
measurement is fabricated.

## `materials` and `material_versions`

A material is a stable identity; its properties live in immutable
versions (MAT-03, decision D10).

`materials`:

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `project_id` | FK → `projects.id` | |
| `name` | string, required | |
| `category` | string | e.g. `epoxy`, `silicone`, `thermoplastic` |
| `created_at` | datetime | |

`material_versions`:

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `material_id` | FK → `materials.id` | |
| `version` | integer | 1-based, increments per material |
| `source` | text | where the values came from; example data says so |
| `properties` | JSON | map of property name → `{value, unit, note?}`; units allowlist-validated (MAT-02, D9) |
| `created_at` | datetime | |

Storing properties as validated JSON keeps v0.1 flexible across material
classes; promote frequently-queried properties to columns only when a
query need actually appears.

## `environment_datasets` and `environment_rows`

`environment_datasets`:

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `project_id` | FK → `projects.id` | |
| `filename` | string | original upload name |
| `row_count` | integer | validated rows stored |
| `started_at`, `ended_at` | datetime | series time span |
| `summary` | JSON | min/mean/max for temperature and humidity |
| `created_at` | datetime | |

`environment_rows`:

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `dataset_id` | FK → `environment_datasets.id` | |
| `timestamp` | datetime | |
| `temperature_c` | float | validated plausible lab range |
| `relative_humidity_percent` | float | validated 0–100 |

## `results`

One row per analysis or Monte Carlo run (RES-01..03). Inputs are copied
into the row so the result stays interpretable after later edits.

| Column | Type | Notes |
|---|---|---|
| `id` | integer PK | |
| `project_id` | FK → `projects.id` | |
| `kind` | string | `bar_benchmark` or `monte_carlo` |
| `material_version_id` | FK → `material_versions.id`, nullable | exact version used, where applicable (MAT-04) |
| `geometry_id` | FK → `geometries.id`, nullable | where applicable |
| `inputs` | JSON | full input set, including Monte Carlo seed |
| `outputs` | JSON | numerical + analytical values, error, or MC statistics |
| `created_at` | datetime | |

## Relationships

```text
projects 1───* geometries
projects 1───* materials 1───* material_versions
projects 1───* environment_datasets 1───* environment_rows
projects 1───* results *───0..1 material_versions
                       *───0..1 geometries
```

## Notes

- Deleting a project should cascade to owned rows and stored files
  (PRJ-05).
- The database file and uploads live under `data/` (or `ESP_DATA_DIR`)
  and are git-ignored. Deleting `data/` resets v0.1 to a clean state.
- When migrations arrive (post-v0.1), this document is the baseline the
  first Alembic revision must reproduce.
