# HTPB/AP composite propellant — material preset

Representative **non-aluminised AP/HTPB composite propellant**
(~86/14 wt% ammonium perchlorate / HTPB binder), seeded into the app
on startup as the material **"HTPB/AP composite propellant"**
(category `propellant`) and assigned to the default grain in the
**"Rocket engine (default)"** project. Source data:
`sample_data/materials/htpb_ap_propellant.json`.

> **Disclaimer.** These are representative published literature values
> for simulation and education. They are **not** a formulation, a
> manufacturing specification, or design data for any real motor.
> Actual propellant properties vary strongly with formulation, cure,
> aging and test conditions, and must be characterised by
> strand-burner and mechanical testing before any design use. This
> document contains no formulation or processing instructions.

## Properties

| Property | Value used | Literature range / note |
|---|---|---|
| Density | 1715 kg/m³ | ~1705–1765 non-aluminised; aluminised ~1750–1780 |
| Young's modulus (initial, RT, low rate) | 5 MPa | 2.5–9 MPa; strongly rate/temperature dependent, ~35 MPa at −50 °C |
| Poisson's ratio | 0.49 | Near-incompressible elastomer; modelling assumption |
| Tensile strength | 0.7 MPa | 0.4–1.0 MPa |
| Elongation at break | 40 % | 25–74 % by formulation/rate |
| Glass transition Tg (binder) | −66 °C | Stiffens/embrittles approaching ~−50 °C |
| Thermal conductivity | 0.23 W/m·K | 0.21–0.25, approximate (ISRO HTPB data table) |
| Specific heat | 1400 J/kg·K | ~1200–1500, approximate |
| Thermal expansion | 1.0×10⁻⁴ /K | Approximate; ≫ metal case materials |
| Burn-rate coefficient a | 5.06 mm/s/MPaⁿ | Derived, see below |
| Burn-rate exponent n | 0.35 | 0.3–0.48 |
| Reference burn rate | 10 mm/s at 7 MPa, 20 °C | ISRO HTPB: 10.72 mm/s at 6.9 MPa |
| Burn-rate temperature sensitivity σ | 0.002 /°C | ~0.1–0.3 %/°C (π_K), approximate |
| Characteristic velocity c* | 1520 m/s | Non-aluminised approx.; aluminised ~1550–1590 |
| Specific impulse | 245 s | Literature 245.7 s; delivered value varies |
| Flame temperature | ~2600 K | Non-aluminised approx.; aluminised ~3000 K+ |
| Product γ | 1.25 | Typical modelling value |

## Behaviour model

- **Mechanical:** viscoelastic rubbery solid above Tg. A single
  Young's modulus is only a small-strain, low-rate approximation;
  real response needs a viscoelastic (Prony-series / WLF) model.
  Under triaxial tension the binder can dewet from AP particles and
  cavitate below the uniaxial tensile strength. Aging hardens the
  binder (modulus up, elongation down). Near-incompressibility
  (ν ≈ 0.49) can cause volumetric locking in displacement-based FEM.
- **Burning:** only exposed surfaces burn; the surface regresses
  normal to itself at the local burn rate. Saint-Robert law
  `r = a(T)·Pⁿ` with `a(T) = a_ref·exp(σ·(T − 20 °C))`, anchored so
  r ≈ 10 mm/s at 7 MPa. High cross-flow over the surface causes
  erosive burning (not modelled). Which surfaces are exposed vs
  inhibited depends on the grain design; burning area is therefore
  a user input in the ballistics panel.
- **Internal ballistics** (Propellant panel,
  `POST /api/propellant/ballistics`):
  - mass generation `ṁ = ρ_p·A_b·r`
  - equilibrium pressure
    `P_c = (ρ_p·c*·a(T)·A_b/A_t)^(1/(1−n))` (SI; a converted from
    mm/s/MPaⁿ in one place in `backend/services/propellant.py`)
  - thrust estimate `F = C_f·P_c·A_t`, C_f default 1.5
  - burn time `t_b = web / r` at constant pressure (estimate only;
    area and pressure evolve during a real burn)

## Default model

The user's own model, `Rocket_engine.step` (AP214 STEP, bbox
103 × 42.6 × 42.9 mm), shipped as `sample_data/cad/default_model.step`
and seeded on startup by `backend/services/seed.py` (disable with
`ESP_SEED_DEFAULTS=0`) into the "Rocket engine (default)" project
with this propellant material assigned; the geometry keeps its
original filename in the app and renders via the STEP 3D preview.

**Swapping in a different model:** replace
`sample_data/cad/default_model.step` with the new file (same name),
or point `DEFAULT_MODEL_PATH` / `DEFAULT_MODEL_FILENAME` in
`backend/services/seed.py` at it; then delete the seeded
"Rocket engine (default)" project in the app (or start from a fresh
data directory) so it re-seeds with the new geometry. Seeding is
idempotent by name and never overwrites existing projects or
materials. If the new model's burning area / web thickness are known,
update the placeholder defaults in
`backend/services/propellant.py` (`DEFAULT_BURNING_AREA_M2`,
`DEFAULT_WEB_THICKNESS_MM`).

## Sources

- Technion AP/HTPB internal ballistics project (2025) — burn-rate
  law, exponent range, density.
- ISRO HTPB propellant development paper — burn rate
  10.72 mm/s at 6.9 MPa; thermal conductivity data table.
- Touidjine et al., *Journal of Polymer Science* (2023), HTPB review —
  Tg, mechanical property ranges.
- PMC6407582, energetic binders review — binder Tg and behaviour.
- HTPB mechanical properties review, ScienceDirect (2025) — modulus,
  tensile strength, elongation ranges and rate/temperature dependence.
