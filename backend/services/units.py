"""Unit validation for material properties and uncertainty variables.

A unit is always required and must be explicit: bare numbers / empty units
and unknown units are rejected. Known property kinds are additionally
restricted to units of the right dimension.
"""
from __future__ import annotations

import math

GENERAL_ALLOWED_UNITS = {
    # pressure / stress / modulus
    "Pa", "kPa", "MPa", "GPa",
    # density
    "kg/m3", "g/cm3",
    # length
    "mm", "cm", "m", "in",
    # dimensionless-ish
    "%", "percent", "dimensionless", "-", "ratio",
    # temperature
    "C", "K",
    # thermal
    "W/mK", "W/(m*K)", "J/kgK", "J/(kg*K)", "1/K",
    # misc benign
    "kg", "g", "s", "mm2", "m2", "N", "J", "W", "Hz",
    "g/mol", "mol/L", "cP", "Pa*s", "mPa*s",
    # propellant / ballistics
    "mm/s", "m/s", "mm/s/MPa^n", "1/C",
}

# (keywords in property name, allowed units) — first match wins.
_DIMENSION_RULES = [
    (("density",), {"kg/m3", "g/cm3"}),
    (("modulus", "strength", "stress", "pressure", "hardness"), {"Pa", "kPa", "MPa", "GPa"}),
    (("thermal_conductivity", "conductivity"), {"W/mK", "W/(m*K)"}),
    (("specific_heat", "heat_capacity"), {"J/kgK", "J/(kg*K)"}),
    (("expansion",), {"1/K"}),
    (("poisson", "ratio", "strain", "elongation", "shrinkage", "absorption", "content"),
     {"%", "percent", "dimensionless", "-", "ratio"}),
    (("temperature", "glass_transition", "melting", "softening"), {"C", "K"}),
    (("thickness", "length", "diameter", "width", "height"), {"mm", "cm", "m", "in"}),
    (("viscosity",), {"cP", "Pa*s", "mPa*s"}),
]

_NON_NEGATIVE_KEYWORDS = ("density", "modulus", "strength", "conductivity",
                          "specific_heat", "heat_capacity", "viscosity", "hardness")


def validate_unit(unit, property_name: str = "") -> str:
    if unit is None or not str(unit).strip():
        raise ValueError(
            f"unit is required and must be explicit for property '{property_name or '?'}'; "
            "bare numbers without units are not accepted")
    unit = str(unit).strip()
    if unit not in GENERAL_ALLOWED_UNITS:
        raise ValueError(
            f"unknown unit '{unit}' for property '{property_name or '?'}'; "
            f"allowed units: {sorted(GENERAL_ALLOWED_UNITS)}")
    name = (property_name or "").lower().replace(" ", "_").replace("-", "_")
    for keywords, allowed in _DIMENSION_RULES:
        if any(k in name for k in keywords):
            if unit not in allowed:
                raise ValueError(
                    f"unit '{unit}' has the wrong dimension for property "
                    f"'{property_name}'; expected one of {sorted(allowed)}")
            break
    return unit


def validate_property(prop: dict) -> dict:
    name = str(prop.get("name") or "").strip()
    if not name:
        raise ValueError("property name is required")
    value = prop.get("value")
    if value is None or isinstance(value, bool):
        raise ValueError(f"property '{name}' requires a numeric value")
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"property '{name}' value must be a number")
    if not math.isfinite(value):
        raise ValueError(f"property '{name}' value must be finite")
    unit = validate_unit(prop.get("unit"), name)
    lname = name.lower()
    if value < 0 and any(k in lname for k in _NON_NEGATIVE_KEYWORDS):
        raise ValueError(f"property '{name}' must not be negative (got {value} {unit})")
    if value == 0 and any(k in lname for k in ("density", "modulus")):
        raise ValueError(f"property '{name}' must be positive (got 0 {unit})")
    uncertainty = prop.get("uncertainty")
    if uncertainty is not None and float(uncertainty) < 0:
        raise ValueError(f"property '{name}' uncertainty must not be negative")
    out = dict(prop)
    out["name"], out["value"], out["unit"] = name, value, unit
    return out
