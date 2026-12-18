"""HTPB/AP composite propellant: default model + internal
ballistics (Saint-Robert burn rate, equilibrium chamber pressure).

Property values live in sample_data/materials/htpb_ap_propellant.json
(representative published literature values; see
docs/materials/htpb_ap_propellant.md). The constants below mirror that
file so the ballistics endpoint can run without a material record;
when a material's properties are supplied they take precedence.

Units: SI internally. The Saint-Robert coefficient `a` is stored in the
conventional strand-burner units (r in mm/s, P in MPa); conversions to
SI happen in exactly one place (_a_si) to avoid unit slips.
"""
from __future__ import annotations

import math

# --- Default model ---------------------------------------------------------
# The user's Rocket_engine.step (AP214, bbox 103 x 42.6 x 42.9 mm), seeded
# as sample_data/cad/default_model.step. Its burning surface cannot be
# derived from the bounding box, so Ab and web thickness are editable
# user inputs with placeholder defaults, not geometry-derived values.
DEFAULT_MODEL = {
    "filename": "Rocket_engine.step",
    "seeded_from": "sample_data/cad/default_model.step",
    "bbox_mm": [103.3, 42.6, 42.9],
}
DEFAULT_BURNING_AREA_M2 = 0.01   # editable placeholder, user input
DEFAULT_WEB_THICKNESS_MM = 10.0  # editable placeholder, user input


# --- Representative AP/HTPB properties (mirror of the preset JSON) ---------
DEFAULT_PROPERTIES = {
    "density_kg_m3": 1715.0,
    "burn_rate_coefficient_a": 5.06,        # mm/s, P in MPa
    "burn_rate_exponent_n": 0.35,
    "burn_rate_temp_sensitivity_per_c": 0.002,
    "characteristic_velocity_m_s": 1520.0,
    "reference_temperature_c": 20.0,
}

# Map material-property names (preset JSON) onto the keys above.
_PROPERTY_KEYS = {
    "density": "density_kg_m3",
    "burn_rate_coefficient_a": "burn_rate_coefficient_a",
    "burn_rate_exponent_n": "burn_rate_exponent_n",
    "burn_rate_temp_sensitivity": "burn_rate_temp_sensitivity_per_c",
    "characteristic_velocity": "characteristic_velocity_m_s",
}


def properties_from_material(material_properties: list | None) -> dict:
    """Ballistics properties, overriding defaults from a material
    version's property list where present."""
    props = dict(DEFAULT_PROPERTIES)
    for p in material_properties or []:
        key = _PROPERTY_KEYS.get(str(p.get("name", "")).strip().lower())
        if key and p.get("value") is not None:
            props[key] = float(p["value"])
    return props


def _a_si(a_mm_s_mpa: float, n: float) -> float:
    """Saint-Robert coefficient in SI: r[m/s] = a_si * P[Pa]**n."""
    return (a_mm_s_mpa / 1000.0) / (1e6 ** n)


def burn_rate_mm_s(pressure_mpa: float, grain_temperature_c: float = 20.0,
                   props: dict = DEFAULT_PROPERTIES) -> float:
    """r = a(T) * P^n, a(T) = a_ref * exp(sigma * (T - T_ref))."""
    if pressure_mpa <= 0:
        raise ValueError("chamber pressure must be positive")
    a = props["burn_rate_coefficient_a"] * math.exp(
        props["burn_rate_temp_sensitivity_per_c"]
        * (grain_temperature_c - props["reference_temperature_c"]))
    return a * pressure_mpa ** props["burn_rate_exponent_n"]


def equilibrium_pressure_pa(burning_area_m2: float, throat_area_m2: float,
                            grain_temperature_c: float = 20.0,
                            props: dict = DEFAULT_PROPERTIES) -> float:
    """Pc where gas generation equals nozzle discharge:

        rho_p * Ab * a(T) * Pc^n = Pc * At / c*
        Pc = (rho_p * c* * a_si(T) * Ab / At) ** (1 / (1 - n))
    """
    n = props["burn_rate_exponent_n"]
    if not 0 <= n < 1:
        raise ValueError("burn rate exponent n must be in [0, 1) for a "
                         "stable equilibrium chamber pressure")
    a_t = props["burn_rate_coefficient_a"] * math.exp(
        props["burn_rate_temp_sensitivity_per_c"]
        * (grain_temperature_c - props["reference_temperature_c"]))
    return (props["density_kg_m3"] * props["characteristic_velocity_m_s"]
            * _a_si(a_t, n) * burning_area_m2 / throat_area_m2) ** (1 / (1 - n))


def run_ballistics(pressure_mpa: float | None = None,
                   grain_temperature_c: float = 20.0,
                   burning_area_m2: float | None = None,
                   throat_area_m2: float | None = None,
                   thrust_coefficient: float = 1.5,
                   web_thickness_mm: float | None = None,
                   props: dict = DEFAULT_PROPERTIES) -> dict:
    """Internal-ballistics estimate. All assumptions are returned with
    the result so the UI can show them next to the numbers."""
    if burning_area_m2 is None:
        burning_area_m2 = DEFAULT_BURNING_AREA_M2
    if web_thickness_mm is None:
        web_thickness_mm = DEFAULT_WEB_THICKNESS_MM
    for label, value in (("burning_area_m2", burning_area_m2),
                         ("web_thickness_mm", web_thickness_mm),
                         ("thrust_coefficient", thrust_coefficient)):
        if value is None or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{label} must be a positive number")
    if throat_area_m2 is not None and throat_area_m2 <= 0:
        raise ValueError("throat_area_m2 must be positive when given")
    if pressure_mpa is None and throat_area_m2 is None:
        raise ValueError("give a chamber pressure, a throat area, or both")

    equilibrium_mpa = None
    if throat_area_m2 is not None:
        equilibrium_mpa = equilibrium_pressure_pa(
            burning_area_m2, throat_area_m2, grain_temperature_c, props) / 1e6
    # Operating pressure: the stated pressure if given, else equilibrium.
    operating_mpa = pressure_mpa if pressure_mpa is not None else equilibrium_mpa

    r_mm_s = burn_rate_mm_s(operating_mpa, grain_temperature_c, props)
    mass_generation = props["density_kg_m3"] * burning_area_m2 * (r_mm_s / 1000)
    result = {
        "inputs": {
            "pressure_mpa": pressure_mpa,
            "grain_temperature_c": grain_temperature_c,
            "burning_area_m2": burning_area_m2,
            "throat_area_m2": throat_area_m2,
            "thrust_coefficient": thrust_coefficient,
            "web_thickness_mm": web_thickness_mm,
        },
        "properties_used": dict(props),
        "operating_pressure_mpa": operating_mpa,
        "equilibrium_pressure_mpa": equilibrium_mpa,
        "burn_rate_mm_s": r_mm_s,
        "mass_generation_rate_kg_s": mass_generation,
        "burn_time_s": web_thickness_mm / r_mm_s,
        "kn_ratio": (burning_area_m2 / throat_area_m2
                     if throat_area_m2 else None),
        "thrust_n": (thrust_coefficient * operating_mpa * 1e6 * throat_area_m2
                     if throat_area_m2 else None),
        "formulas": {
            "burn_rate": "r = a(T) * P^n,  a(T) = a_ref * exp(sigma*(T - 20 C))"
                         "  [r mm/s, P MPa]",
            "mass_generation": "mdot = rho_p * Ab * r",
            "equilibrium_pressure": "Pc = (rho_p * c* * a(T) * Ab / At)"
                                    "^(1/(1-n))  [SI]",
            "thrust": "F = Cf * Pc * At",
            "burn_time": "t_b = web / r  (constant-pressure estimate)",
        },
        "assumptions": [
            "Saint-Robert burn rate with representative AP/HTPB constants; "
            "no erosive burning, no pressure-coupled response.",
            "Burning area is held constant; a real grain's burning "
            "area evolves as the surface regresses.",
            "Burning area and web thickness are user inputs (defaults "
            "are placeholders); they are not derived from the default "
            "model's geometry.",
            "c* and Cf are estimates; delivered thrust/Isp depend on "
            "nozzle expansion, losses and ambient pressure.",
            "Literature values for simulation/education - characterise "
            "real propellant by strand-burner testing before design use.",
        ],
    }
    return result


def defaults_payload() -> dict:
    """Defaults the frontend panel pre-fills from (single source)."""
    return {
        "model": dict(DEFAULT_MODEL),
        "burning_area_m2": DEFAULT_BURNING_AREA_M2,
        "web_thickness_mm": DEFAULT_WEB_THICKNESS_MM,
        "properties": dict(DEFAULT_PROPERTIES),
        "default_pressure_mpa": 7.0,
        "default_grain_temperature_c": 20.0,
        "default_thrust_coefficient": 1.5,
    }
