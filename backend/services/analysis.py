"""Monte Carlo uncertainty propagation (no expression eval) and the 1D
linear-elastic bar FEM benchmark with a closed-form analytical reference."""
from __future__ import annotations

import math
from datetime import datetime, timezone

import numpy as np

from .. import __version__


def provenance(method: str) -> dict:
    return {
        "software_version": __version__,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "method": method,
    }


def _param(params: dict, *names, required=True):
    for n in names:
        if params.get(n) is not None:
            return float(params[n])
    if required:
        raise ValueError(f"missing distribution parameter; expected one of {names}")
    return None


def validate_variable(var: dict) -> dict:
    dist = var.get("distribution")
    params = var.get("params") or {}
    if dist == "normal":
        mean = _param(params, "mean", "mu")
        std = _param(params, "std", "sigma")
        if std <= 0:
            raise ValueError(f"variable '{var.get('name')}': normal std must be > 0")
        norm = {"mean": mean, "std": std}
    elif dist == "uniform":
        low = _param(params, "low", "min")
        high = _param(params, "high", "max")
        if not low < high:
            raise ValueError(f"variable '{var.get('name')}': uniform low must be < high")
        norm = {"low": low, "high": high}
    elif dist == "lognormal":
        # mu/sigma are the mean/std of the underlying normal (log-space).
        mu = _param(params, "mu", "mean")
        sigma = _param(params, "sigma", "std")
        if sigma <= 0:
            raise ValueError(f"variable '{var.get('name')}': lognormal sigma must be > 0")
        norm = {"mu": mu, "sigma": sigma}
    else:
        raise ValueError(
            f"variable '{var.get('name')}': distribution must be normal|uniform|lognormal, got '{dist}'")
    return {"name": var["name"], "unit": var["unit"], "distribution": dist, "params": norm}


def run_monte_carlo(variables: list[dict], operation: str, n_samples: int, seed: int) -> dict:
    rng = np.random.Generator(np.random.PCG64(seed))
    samples = []
    for var in variables:
        p = var["params"]
        if var["distribution"] == "normal":
            samples.append(rng.normal(p["mean"], p["std"], n_samples))
        elif var["distribution"] == "uniform":
            samples.append(rng.uniform(p["low"], p["high"], n_samples))
        else:
            samples.append(rng.lognormal(p["mu"], p["sigma"], n_samples))
    if operation == "identity":
        result = samples[0]
    elif operation == "sum":
        result = np.sum(samples, axis=0)
    elif operation == "product":
        result = np.prod(samples, axis=0)
    else:
        raise ValueError("operation must be sum|product|identity")

    mean = float(np.mean(result))
    std = float(np.std(result, ddof=1)) if n_samples > 1 else 0.0
    half = 1.96 * std / math.sqrt(n_samples)
    counts, edges = np.histogram(result, bins=30)

    checkpoints = np.unique(np.round(
        np.logspace(math.log10(min(100, n_samples)), math.log10(n_samples), 20)).astype(int))
    checkpoints = checkpoints[(checkpoints >= 1) & (checkpoints <= n_samples)]
    if len(checkpoints) == 0 or checkpoints[-1] != n_samples:
        checkpoints = np.append(checkpoints, n_samples)
    cumulative = np.cumsum(result)
    convergence = [{"n": int(c), "running_mean": float(cumulative[c - 1] / c),
                    "mean": float(cumulative[c - 1] / c)}
                   for c in checkpoints]

    return {
        "operation": operation,
        "variables": variables,
        "n_samples": n_samples,
        "seed": seed,
        "mean": mean,
        "median": float(np.median(result)),
        "std": std,
        "quantiles": {str(q): float(np.quantile(result, q / 100.0))
                      for q in (5, 25, 75, 95)},
        "ci95_mean": {"low": mean - half, "high": mean + half},
        "ci95": {"low": mean - half, "high": mean + half},
        "histogram": {"counts": [int(c) for c in counts],
                      "edges": [float(e) for e in edges], "bins": 30},
        "convergence": convergence,
        "provenance": provenance(
            "Monte Carlo with numpy Generator(PCG64(seed)); "
            f"operation={operation} over {len(variables)} variable(s)"),
    }


def _solve_tridiagonal(a, b, c, d):
    """Thomas algorithm. a=sub, b=diag, c=super, d=rhs (lists, len n)."""
    n = len(d)
    cp, dp = [0.0] * n, [0.0] * n
    cp[0] = c[0] / b[0]
    dp[0] = d[0] / b[0]
    for i in range(1, n):
        m = b[i] - a[i] * cp[i - 1]
        cp[i] = c[i] / m if i < n - 1 else 0.0
        dp[i] = (d[i] - a[i] * dp[i - 1]) / m
    x = [0.0] * n
    x[-1] = dp[-1]
    for i in range(n - 2, -1, -1):
        x[i] = dp[i] - cp[i] * x[i + 1]
    return x


def run_bar_benchmark(length_mm, area_mm2, youngs_modulus_mpa, force_n,
                      element_counts, area_end_mm2=None) -> dict:
    """1D linear elastic bar, fixed at x=0, tip force at x=L.

    Units: mm, mm^2, MPa (= N/mm^2), N -> displacement in mm, stress in MPa.
    Optional linear area taper A(x) from area_mm2 to area_end_mm2; the
    analytical tip displacement is (F/E) * integral_0^L dx/A(x), which has
    the closed form (F*L/(E*(A1-A0))) * ln(A1/A0). FEM elements use the
    area at the element midpoint, so the tapered case converges under
    refinement while the prismatic case is exact on any mesh.
    """
    L, A0, E, F = length_mm, area_mm2, youngs_modulus_mpa, force_n
    A1 = area_end_mm2 if area_end_mm2 is not None else A0
    tapered = A1 != A0
    if tapered:
        analytical_disp = (F * L / (E * (A1 - A0))) * math.log(A1 / A0)
    else:
        analytical_disp = F * L / (E * A0)
    analytical = {
        "tip_displacement_mm": analytical_disp,
        "stress_mpa": F / A0,
        "max_stress_mpa": F / min(A0, A1),
        "tapered": tapered,
    }

    meshes = []
    for n in element_counts:
        h = L / n
        # Free DOFs are nodes 1..n (node 0 fixed). Element i connects
        # nodes i and i+1 with stiffness k_i = E*A(midpoint)/h.
        k = [E * (A0 + (A1 - A0) * ((i + 0.5) * h / L)) / h for i in range(n)]
        diag = [(k[i] + k[i + 1]) if i < n - 1 else k[i] for i in range(n)]
        off = [-k[i + 1] for i in range(n - 1)] if n > 1 else []
        sub = [0.0] + off
        sup = off + [0.0]
        rhs = [0.0] * (n - 1) + [F]
        u = _solve_tridiagonal(sub, diag, sup, rhs)
        tip = u[-1]
        err = abs(tip - analytical_disp)
        meshes.append({
            "n_elements": n,
            "tip_displacement_mm": tip,
            "error_vs_analytical": err,
            "relative_error": err / abs(analytical_disp) if analytical_disp else 0.0,
        })

    return {
        "inputs": {"length_mm": L, "area_mm2": A0, "area_end_mm2": A1,
                   "youngs_modulus_mpa": E, "force_n": F,
                   "element_counts": list(element_counts)},
        "analytical": analytical,
        "analytical_tip_displacement_mm": analytical_disp,
        "meshes": meshes,
        "results": meshes,
        "provenance": provenance(
            "1D FEM bar elements (midpoint area, Thomas solver) vs closed-form "
            "analytical tip displacement; fixed at x=0, tip force at x=L"),
    }
