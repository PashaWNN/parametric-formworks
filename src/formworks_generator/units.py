"""Unit conversion for formwork parameters."""

from __future__ import annotations


def parameter_length_scale(unit_mode: str, scene_scale_length: float) -> float:
    """Return the multiplier from an entered parameter to Blender units.

    Blender stores object geometry in Blender units. With scene Unit Scale S,
    one Blender unit represents S meters. Therefore a millimetre occupies
    0.001 / S Blender units.
    """

    if unit_mode == "BLENDER_UNITS":
        return 1.0
    if unit_mode != "MILLIMETERS":
        raise ValueError(f"Unsupported parameter unit mode: {unit_mode!r}")
    if scene_scale_length <= 0.0:
        raise ValueError("Scene unit scale must be greater than zero")
    return 0.001 / scene_scale_length

