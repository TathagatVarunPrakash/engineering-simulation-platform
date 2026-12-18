"""Pydantic v2 request schemas."""
from __future__ import annotations

import math
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .services.analysis import validate_variable
from .services.units import validate_property, validate_unit

MATERIAL_CATEGORIES = {"polymer", "elastomer", "composite", "metal",
                       "ceramic", "thermoplastic", "silicone", "epoxy",
                       "propellant"}
GEOMETRY_UNITS = {"mm", "cm", "m", "in"}


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    description: str = ""


class ProjectPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=300)
    description: Optional[str] = None


class MaterialProperty(BaseModel):
    name: str
    value: float
    unit: str
    source: Optional[str] = None
    test_method: Optional[str] = None
    temperature_c: Optional[float] = None
    uncertainty: Optional[float] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def _validate(self):
        validate_property(self.model_dump())
        return self


def _validate_properties(props):
    names = [p.name.strip().lower() for p in props]
    if len(names) != len(set(names)):
        raise ValueError("duplicate property names in one material version")
    return props


class MaterialCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    category: str
    description: str = ""
    source: str = ""
    properties: list[MaterialProperty] = []
    change_note: str = "initial version"

    @field_validator("category")
    @classmethod
    def _category(cls, v):
        if v not in MATERIAL_CATEGORIES:
            raise ValueError(
                f"category must be one of {sorted(MATERIAL_CATEGORIES)}, got '{v}'")
        return v

    @field_validator("properties")
    @classmethod
    def _props(cls, v):
        return _validate_properties(v)


class MaterialVersionCreate(BaseModel):
    properties: list[MaterialProperty]
    change_note: str = ""

    @field_validator("properties")
    @classmethod
    def _props(cls, v):
        return _validate_properties(v)


class AssignmentCreate(BaseModel):
    geometry_id: str
    material_id: str
    material_version_id: Optional[str] = None
    body_name: str = ""


class UncertaintyVariable(BaseModel):
    name: str = Field(min_length=1)
    unit: str
    distribution: str
    params: dict[str, Any]

    @model_validator(mode="after")
    def _validate(self):
        validate_unit(self.unit, self.name)
        validate_variable(self.model_dump())
        return self


class UncertaintyRunRequest(BaseModel):
    variables: list[UncertaintyVariable] = Field(min_length=1)
    operation: str = "identity"
    n_samples: int = Field(ge=100, le=200000)
    seed: int  # required: reproducibility is mandatory
    project_id: Optional[str] = None

    @model_validator(mode="after")
    def _validate(self):
        if self.operation not in {"sum", "product", "identity"}:
            raise ValueError("operation must be sum|product|identity")
        if self.operation == "identity" and len(self.variables) != 1:
            raise ValueError("operation 'identity' requires exactly one variable; "
                             "use 'sum' or 'product' for several variables")
        return self


class BenchmarkBarRequest(BaseModel):
    length_mm: float = Field(gt=0)
    area_mm2: float = Field(gt=0)
    area_end_mm2: Optional[float] = Field(default=None, gt=0)
    youngs_modulus_mpa: float = Field(gt=0)
    force_n: float
    element_counts: list[int] = Field(min_length=1)
    project_id: Optional[str] = None

    @model_validator(mode="after")
    def _validate(self):
        for v in (self.length_mm, self.area_mm2, self.youngs_modulus_mpa, self.force_n):
            if not math.isfinite(v):
                raise ValueError("benchmark inputs must be finite")
        if self.force_n == 0:
            raise ValueError("force_n must be non-zero")
        for n in self.element_counts:
            if n < 1 or n > 100000:
                raise ValueError("each element count must be between 1 and 100000")
        return self


class BallisticsRequest(BaseModel):
    """Internal-ballistics estimate. Give pressure, throat area, or
    both (both: burn rate at the stated pressure, equilibrium pressure
    reported alongside). Defaults: default grain burning area/web."""
    pressure_mpa: Optional[float] = Field(default=None, gt=0)
    grain_temperature_c: float = 20.0
    burning_area_m2: Optional[float] = Field(default=None, gt=0)
    throat_area_m2: Optional[float] = Field(default=None, gt=0)
    thrust_coefficient: float = Field(default=1.5, gt=0)
    web_thickness_mm: Optional[float] = Field(default=None, gt=0)
    material_id: Optional[str] = None
    project_id: Optional[str] = None

    @model_validator(mode="after")
    def _validate(self):
        if self.pressure_mpa is None and self.throat_area_m2 is None:
            raise ValueError(
                "give pressure_mpa, throat_area_m2, or both")
        for v in (self.pressure_mpa, self.grain_temperature_c,
                  self.burning_area_m2, self.throat_area_m2,
                  self.thrust_coefficient, self.web_thickness_mm):
            if v is not None and not math.isfinite(v):
                raise ValueError("ballistics inputs must be finite")
        return self
