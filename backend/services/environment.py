"""Environment CSV validation.

Format: timestamp,temperature,temperature_unit,relative_humidity,humidity_unit
        [,pressure,pressure_unit]
Any invalid row rejects the whole import (nothing is stored) with a list of
row-level validation errors.
"""
from __future__ import annotations

import csv
import io
import statistics
from datetime import datetime, timezone

TEMP_UNITS = {"C", "K", "F"}
HUMIDITY_UNITS = {"percent", "%"}
PRESSURE_UNITS = {"Pa", "kPa", "MPa", "bar", "atm"}
REQUIRED = ["timestamp", "temperature", "temperature_unit",
            "relative_humidity", "humidity_unit"]


class EnvironmentValidationError(ValueError):
    def __init__(self, errors):
        super().__init__("environment CSV validation failed")
        self.errors = errors


def _to_celsius(value: float, unit: str) -> float:
    if unit == "C":
        return value
    if unit == "K":
        return value - 273.15
    return (value - 32.0) * 5.0 / 9.0  # F


def _parse_timestamp(raw: str) -> datetime:
    text = raw.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def parse_environment_csv(data: bytes) -> dict:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise EnvironmentValidationError(
            [{"row": 0, "field": "file", "message": "file is not valid UTF-8 CSV"}])
    reader = csv.DictReader(io.StringIO(text))
    errors = []
    if reader.fieldnames is None:
        raise EnvironmentValidationError(
            [{"row": 0, "field": "header", "message": "CSV has no header row"}])
    headers = [h.strip() for h in reader.fieldnames if h]
    for col in REQUIRED:
        if col not in headers:
            errors.append({"row": 0, "field": col,
                           "message": f"missing required column '{col}'"})
    if errors:
        raise EnvironmentValidationError(errors)
    has_pressure = "pressure" in headers or "pressure_unit" in headers
    if has_pressure and not ("pressure" in headers and "pressure_unit" in headers):
        raise EnvironmentValidationError([{
            "row": 0, "field": "pressure",
            "message": "pressure and pressure_unit columns must appear together"}])

    temps_c, rhs, stamps, seen = [], [], [], {}
    rows = list(reader)
    if not rows:
        raise EnvironmentValidationError(
            [{"row": 0, "field": "file", "message": "CSV contains no data rows"}])

    for i, row in enumerate(rows, start=2):  # row 1 is the header
        def val(col):
            v = row.get(col)
            return v.strip() if isinstance(v, str) else v

        raw_ts = val("timestamp")
        dt = None
        if not raw_ts:
            errors.append({"row": i, "field": "timestamp", "message": "missing timestamp"})
        else:
            try:
                dt = _parse_timestamp(raw_ts)
            except ValueError:
                errors.append({"row": i, "field": "timestamp",
                               "message": f"unparseable ISO timestamp '{raw_ts}'"})
        if dt is not None:
            if dt in seen:
                errors.append({"row": i, "field": "timestamp",
                               "message": f"duplicate timestamp '{raw_ts}' (first seen on row {seen[dt]})"})
            else:
                seen[dt] = i
                stamps.append(dt)

        temp = None
        if not val("temperature"):
            errors.append({"row": i, "field": "temperature", "message": "missing temperature"})
        else:
            try:
                temp = float(val("temperature"))
            except ValueError:
                errors.append({"row": i, "field": "temperature",
                               "message": f"temperature '{val('temperature')}' is not a number"})
        t_unit = val("temperature_unit")
        if t_unit not in TEMP_UNITS:
            errors.append({"row": i, "field": "temperature_unit",
                           "message": f"temperature_unit must be one of {sorted(TEMP_UNITS)}, got '{t_unit}'"})
        elif temp is not None:
            temps_c.append(_to_celsius(temp, t_unit))

        rh = None
        if not val("relative_humidity"):
            errors.append({"row": i, "field": "relative_humidity",
                           "message": "missing relative_humidity"})
        else:
            try:
                rh = float(val("relative_humidity"))
            except ValueError:
                errors.append({"row": i, "field": "relative_humidity",
                               "message": f"relative_humidity '{val('relative_humidity')}' is not a number"})
        h_unit = val("humidity_unit")
        if h_unit not in HUMIDITY_UNITS:
            errors.append({"row": i, "field": "humidity_unit",
                           "message": f"humidity_unit must be one of {sorted(HUMIDITY_UNITS)}, got '{h_unit}'"})
        elif rh is not None:
            if not (0.0 <= rh <= 100.0):
                errors.append({"row": i, "field": "relative_humidity",
                               "message": f"relative humidity {rh} is outside the physically possible range 0-100"})
            else:
                rhs.append(rh)

        if has_pressure:
            if not val("pressure"):
                errors.append({"row": i, "field": "pressure", "message": "missing pressure"})
            else:
                try:
                    p = float(val("pressure"))
                    if p <= 0:
                        errors.append({"row": i, "field": "pressure",
                                       "message": "pressure must be positive"})
                except ValueError:
                    errors.append({"row": i, "field": "pressure",
                                   "message": f"pressure '{val('pressure')}' is not a number"})
            if val("pressure_unit") not in PRESSURE_UNITS:
                errors.append({"row": i, "field": "pressure_unit",
                               "message": f"pressure_unit must be one of {sorted(PRESSURE_UNITS)}, got '{val('pressure_unit')}'"})

    if errors:
        raise EnvironmentValidationError(errors)

    return {
        "count": len(rows),
        "start": min(stamps).isoformat(),
        "end": max(stamps).isoformat(),
        "temperature_c": {"min": min(temps_c), "max": max(temps_c),
                          "mean": statistics.fmean(temps_c), "unit": "C"},
        "relative_humidity_percent": {"min": min(rhs), "max": max(rhs),
                                      "mean": statistics.fmean(rhs), "unit": "percent"},
        "has_pressure": has_pressure,
    }
