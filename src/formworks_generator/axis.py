"""Vertical-axis rules shared by Blender integration and unit tests."""

from __future__ import annotations

from collections.abc import Sequence

from .models import ModelDimensions


def canonical_dimensions(
    object_dimensions: Sequence[float], vertical_axis: str
) -> ModelDimensions:
    """Map source-local bounding dimensions to CAD width/length/height.

    The canonical CAD model always extrudes along +Z. X and Y choices rotate
    that frame onto the requested source-local vertical axis.
    """

    if len(object_dimensions) != 3:
        raise ValueError("Object dimensions must contain X, Y and Z")

    x, y, z = (float(value) for value in object_dimensions)
    if vertical_axis == "Z":
        return ModelDimensions(width=x, length=y, height=z)
    if vertical_axis == "X":
        return ModelDimensions(width=z, length=y, height=x)
    if vertical_axis == "Y":
        return ModelDimensions(width=x, length=z, height=y)
    raise ValueError(f"Unsupported vertical axis: {vertical_axis!r}")

