# Experimental Validation — Outline (Stub)

Status: **stub / outline only.** No experimental validation has been
performed for v0.1, and no claim of physical accuracy is made. This file
records how validation *would* be done for the benign polymer systems in
scope, so that future work starts from a plan rather than improvisation.
Verification of the code against mathematics is covered separately in
`verification_plan.md`.

## Scope reminder

Benign materials only: polymers, silicone, epoxy, thermoplastics, in
ordinary laboratory conditions. Nothing in this outline extends beyond
that scope.

## What would be validated, eventually

1. **Material property inputs** — that the values entered for a specific
   epoxy/silicone/thermoplastic batch match measured or manufacturer
   data for that batch, with source, date, temperature and humidity
   recorded alongside (the versioned material record is the natural
   home for this).
2. **Environment logging** — that uploaded temperature/humidity series
   agree with a calibrated reference instrument over the same period,
   within the instrument's stated accuracy.
3. **Geometry measurement** — that STL-derived dimensions (bounding box,
   volume) of a printed/moulded tensile specimen agree with calliper /
   mass-and-density measurements of the physical specimen, within
   manufacturing tolerance.
4. **Simple mechanical response** — that a measured load–extension curve
   for a benign polymer specimen in its linear region is consistent with
   the entered Young's modulus and specimen cross-section, within
   combined measurement uncertainty. (Linear-elastic consistency check
   only; this platform makes no prediction of how or when a
   component breaks.)

## Outline of a future validation exercise

- **Question:** one sentence, stated before data collection.
- **Specimens:** material, batch, manufacture route, dimensions measured
  per specimen; count and rationale.
- **Instrumentation:** instruments, calibration status, resolution,
  sampling rate.
- **Conditions:** laboratory temperature/humidity logged via the
  environment-CSV path, so conditions are part of the project record.
- **Procedure:** step-by-step, repeatable by a second person.
- **Analysis:** pre-declared comparison metric and acceptance band,
  derived from measurement uncertainty — not chosen after seeing data.
- **Uncertainty budget:** instrument, specimen variability, and input
  property uncertainty propagated with the seeded Monte Carlo tool.
- **Records:** raw data files stored with the project; material version
  and result IDs cited so the comparison is reproducible.
- **Outcome:** pass/fail against the pre-declared band, discrepancies
  discussed honestly, limitations stated.

## Reporting template (to be filled per exercise)

| Field | Entry |
|---|---|
| Date / operator | |
| Project / result IDs in this platform | |
| Material (name, batch, material version ID) | |
| Specimen geometry (file, measured dimensions) | |
| Instruments + calibration | |
| Environment (dataset ID, temp/RH range) | |
| Pre-declared metric + acceptance band | |
| Measured result ± uncertainty | |
| Platform prediction ± uncertainty | |
| Agreement? Discrepancies and likely causes | |
| Limitations | |

## Limitations of this stub

Until an exercise above is actually run and reported, all platform
outputs are unverified against physical reality, however well verified
the arithmetic is. Example material values in `sample_data/` are
illustrative and must never be treated as measured data.
