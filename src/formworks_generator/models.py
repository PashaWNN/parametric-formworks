"""Blender-independent data passed to the CAD generator."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class ModelDimensions:
    width: float
    length: float
    height: float

    def validate(self) -> None:
        values = (self.width, self.length, self.height)
        if not all(isfinite(value) and value > 0.0 for value in values):
            raise ValueError("The evaluated object must have three positive dimensions")


@dataclass(frozen=True, slots=True)
class FormworkParameters:
    offset: float = 8.0
    height_offset: float = 5.0
    corner_radius: float = 5.0
    thickness: float = 3.0
    connector_length: float = 8.0
    stiffener_width: float = 3.0
    stiffener_height: float = 3.0
    mold_half_gap: float = 5.0
    tessellation_tolerance: float = 0.05

    def validate_for(self, model: ModelDimensions) -> None:
        model.validate()
        values = (
            self.offset,
            self.height_offset,
            self.corner_radius,
            self.connector_length,
            self.stiffener_width,
            self.stiffener_height,
            self.mold_half_gap,
        )
        if not all(isfinite(value) and value >= 0.0 for value in values):
            raise ValueError("Formwork dimensions cannot be negative")
        if not isfinite(self.thickness) or self.thickness <= 0.0:
            raise ValueError("Thickness must be greater than zero")
        if not isfinite(self.tessellation_tolerance) or self.tessellation_tolerance <= 0.0:
            raise ValueError("Tessellation tolerance must be greater than zero")

        half_width = model.width / 2.0 + self.offset
        half_length = model.length / 2.0 + self.offset
        if self.corner_radius >= min(half_width, half_length):
            raise ValueError(
                "Corner radius must be smaller than both inner half-dimensions"
            )


@dataclass(frozen=True, slots=True)
class GeneratedFormwork:
    vertices: tuple[tuple[float, float, float], ...]
    triangles: tuple[tuple[int, int, int], ...]
    inner_volume: float
