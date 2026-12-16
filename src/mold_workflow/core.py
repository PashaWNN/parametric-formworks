"""Model-independent identity, unit, and dependency rules for the new workflow."""

from __future__ import annotations

from math import isfinite, sqrt
from uuid import uuid4

SCHEMA_VERSION = 1
STAGES = ("PREPARE", "ANALYZE", "REGIONS", "GROW", "PARTS", "LOCKS", "FORMWORKS")
STAGE_LABELS = {
    "PREPARE": "Prepare",
    "ANALYZE": "Analyze",
    "REGIONS": "Regions",
    "GROW": "Grow Structure",
    "PARTS": "Mold Parts",
    "LOCKS": "Locks",
    "FORMWORKS": "Formworks",
}
DEPENDENCIES = {
    "SOURCE": STAGES,
    "UNITS": STAGES,
    "WORKING": STAGES[2:],
    "DIRECTION": STAGES[1:],
    "REGIONS": STAGES[3:],
    "BLOCK": STAGES[3:],
    "INTERFACES": STAGES[4:],
    "PARTS": STAGES[5:],
    "LOCK": ("LOCKS",),
    "FORMWORK_TEMPLATE": ("FORMWORKS",),
    "LABEL": (),
    "SELECTION": (),
}


def new_id() -> str:
    return uuid4().hex


def affected_stages(change: str) -> tuple[str, ...]:
    return DEPENDENCIES[change]


def normalized_vector(values) -> tuple[float, float, float]:
    values = tuple(float(value) for value in values)
    if len(values) != 3 or not all(isfinite(value) for value in values):
        raise ValueError("Direction must contain three finite numbers")
    length = sqrt(sum(value * value for value in values))
    if length < 1.0e-12:
        raise ValueError("A pull direction cannot have zero length")
    return tuple(value / length for value in values)


def millimeters_per_blender_unit(scale_length: float) -> float:
    if not isfinite(scale_length) or scale_length <= 0.0:
        raise ValueError("Scene Unit Scale must be greater than zero")
    return 1000.0 * scale_length


def unique_name(proposed: str, existing) -> str:
    proposed = proposed.strip() or "Mold Project"
    names = set(existing)
    if proposed not in names:
        return proposed
    index = 2
    while f"{proposed} {index}" in names:
        index += 1
    return f"{proposed} {index}"
