# Sample Data

Benign demonstration data for the README demo workflow
(`Polymer_Benchmark_01`). Everything here is generated deterministically
by `scripts/generate_sample_data.py` — regenerate any time with:

```bash
python scripts/generate_sample_data.py
```

The generator parses the STL back and verifies triangle count, bounding
box and watertight/manifold status before reporting success.

## Contents

| File | What it is |
|---|---|
| `cad/polymer_tensile_specimen.stl` | Tensile-specimen-like dogbone: 2D dogbone profile extruded to 3 mm. Binary STL, millimetres, watertight. 188 triangles; bounding box 100 × 20 × 3 mm (20 mm grips, 10 mm gauge section, smooth transitions); signed volume 4890 mm³. |
| `environment/lab_environment_sample.csv` | 48 hourly laboratory rows: `timestamp,temperature,temperature_unit,relative_humidity,humidity_unit`, with a gentle diurnal cycle (roughly 20.6–23.5 °C, 41–54 % RH). Synthetic but realistic. |
| `materials/epoxy_sample.json` | Example epoxy properties as value + unit + note, with source. |
| `materials/silicone_sample.json` | Example silicone-rubber properties as value + unit + note, with source. |
| `materials/htpb_ap_propellant.json` | HTPB/AP composite propellant preset in the app's material property-list format; representative published literature values, seeded on startup. See `docs/materials/htpb_ap_propellant.md`. |
| `cad/default_model.step` | The user's default model (original filename `Rocket_engine.step`, AP214 STEP, bbox 103 x 42.6 x 42.9 mm); seeded as the default project geometry with the HTPB/AP propellant assigned. Replace this file to swap the default model. |

## Important

- Material values are **illustrative example values only** — not measured
  data, not manufacturer data, and not for design use. Each JSON file
  says so in its `source` field; keep that labelling if you copy them
  into the app.
- The environment series is synthetic. It demonstrates the upload /
  validation path; it is not a record of any real laboratory.
- STL is unitless by format; this file's coordinates are millimetres.
  Declare `mm` (the default) when uploading.
- The HTPB/AP preset holds representative literature property values
  for simulation/education only - not a formulation or manufacturing
  specification. See `docs/materials/htpb_ap_propellant.md`.
