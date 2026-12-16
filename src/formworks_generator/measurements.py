"""Evaluated Blender mesh bounds and volume calculations."""

from __future__ import annotations

from dataclasses import dataclass

import bmesh
from mathutils import Vector


@dataclass(frozen=True, slots=True)
class MeshMeasurement:
    dimensions: tuple[float, float, float]
    center_in_scaled_frame: Vector
    volume: float
    is_manifold: bool


def measure_evaluated_mesh(obj, depsgraph) -> MeshMeasurement:
    """Measure the modifier-evaluated mesh in world-sized, source-local axes."""

    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=False, depsgraph=depsgraph)
    if mesh is None:
        raise ValueError("Could not evaluate mesh")

    try:
        if not mesh.vertices:
            raise ValueError("Mesh has no vertices")

        _location, _rotation, scale = evaluated.matrix_world.decompose()
        scaled_points = [
            Vector((vertex.co.x * scale.x, vertex.co.y * scale.y, vertex.co.z * scale.z))
            for vertex in mesh.vertices
        ]
        minimum = Vector(
            tuple(min(point[index] for point in scaled_points) for index in range(3))
        )
        maximum = Vector(
            tuple(max(point[index] for point in scaled_points) for index in range(3))
        )

        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            is_manifold = bool(bm.edges) and all(edge.is_manifold for edge in bm.edges)
            bm.transform(evaluated.matrix_world)
            volume = abs(float(bm.calc_volume(signed=True)))
        finally:
            bm.free()

        dimensions = maximum - minimum
        return MeshMeasurement(
            dimensions=tuple(float(value) for value in dimensions),
            center_in_scaled_frame=(minimum + maximum) / 2.0,
            volume=volume,
            is_manifold=is_manifold,
        )
    finally:
        evaluated.to_mesh_clear()

