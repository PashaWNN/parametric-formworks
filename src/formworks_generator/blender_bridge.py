"""Convert generated CAD triangles into placed Blender objects."""

from __future__ import annotations

from math import pi

import bpy
from mathutils import Matrix


def axis_rotation(vertical_axis: str) -> Matrix:
    """Return canonical-Z to requested source-local vertical rotation."""

    if vertical_axis == "Z":
        return Matrix.Identity(4)
    if vertical_axis == "X":
        return Matrix.Rotation(pi / 2.0, 4, "Y")
    if vertical_axis == "Y":
        return Matrix.Rotation(-pi / 2.0, 4, "X")
    raise ValueError(f"Unsupported vertical axis: {vertical_axis!r}")


def create_formwork_object(
    *, source, measurement, generated, vertical_axis: str, model_height: float
):
    mesh = bpy.data.meshes.new(f"{source.name}_Formwork")
    mesh.from_pydata(generated.vertices, (), generated.triangles)
    mesh.validate(verbose=False)
    mesh.update(calc_edges=True)

    formwork = bpy.data.objects.new(f"{source.name}_Formwork", mesh)
    destination = source.users_collection[0] if source.users_collection else bpy.context.collection
    destination.objects.link(formwork)

    location, rotation, _scale = source.matrix_world.decompose()
    source_frame = Matrix.Translation(location) @ rotation.to_matrix().to_4x4()
    anchor = Matrix.Translation(measurement.center_in_scaled_frame)
    bottom_align = Matrix.Translation((0.0, 0.0, -model_height / 2.0))
    formwork.matrix_world = (
        source_frame @ anchor @ axis_rotation(vertical_axis) @ bottom_align
    )

    formwork["formworks_generator"] = True
    formwork["formworks_source"] = source.name_full
    formwork["formworks_vertical_axis"] = vertical_axis
    formwork["formworks_inner_volume"] = generated.inner_volume
    formwork["formworks_mesh_volume"] = measurement.volume
    formwork["formworks_target_volume"] = generated.inner_volume - measurement.volume
    return formwork

