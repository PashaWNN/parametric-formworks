"""Headless Blender integration smoke test for an installed extension package."""

from __future__ import annotations

from math import isclose

import bpy
from mathutils import Vector


def create_box(name: str, dimensions: tuple[float, float, float]):
    x, y, z = (value / 2.0 for value in dimensions)
    vertices = (
        (-x, -y, -z),
        (x, -y, -z),
        (x, y, -z),
        (-x, y, -z),
        (-x, -y, z),
        (x, -y, z),
        (x, y, z),
        (-x, y, z),
    )
    faces = (
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    )
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, (), faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def create_stacked_boxes(name: str):
    """Create two overlapping-in-plan solids separated by a shallow Z gap."""

    vertices = []
    faces = []
    for center_z, dimensions in ((-0.1, (2.0, 2.0, 0.2)), (0.2, (2.0, 2.0, 0.2))):
        x, y, z = (value / 2.0 for value in dimensions)
        offset = len(vertices)
        vertices.extend(
            (
                (-x, -y, center_z - z),
                (x, -y, center_z - z),
                (x, y, center_z - z),
                (-x, y, center_z - z),
                (-x, -y, center_z + z),
                (x, -y, center_z + z),
                (x, y, center_z + z),
                (-x, y, center_z + z),
            )
        )
        faces.extend(
            tuple(offset + index for index in face)
            for face in (
                (0, 3, 2, 1),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            )
        )
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, (), faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def main() -> None:
    assert hasattr(bpy.types.Scene, "formworks_settings"), "Extension is not enabled"

    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    dimensions = (14.2, 21.6, 15.3)
    source = create_box("ReferenceMold", dimensions)
    source.location = (3.0, -2.0, 4.0)
    source.rotation_euler = (0.1, 0.2, 0.3)
    source.select_set(True)
    bpy.context.view_layer.objects.active = source

    expected_mesh_volume = dimensions[0] * dimensions[1] * dimensions[2]
    expected_inner_z = 22615.41427169682
    generated_objects = []
    heights = {"Z": dimensions[2], "X": dimensions[0], "Y": dimensions[1]}
    local_verticals = {
        "Z": Vector((0.0, 0.0, 1.0)),
        "X": Vector((1.0, 0.0, 0.0)),
        "Y": Vector((0.0, 1.0, 0.0)),
    }

    for axis in ("Z", "X", "Y"):
        bpy.context.scene.formworks_settings.parameter_units = "BLENDER_UNITS"
        bpy.context.scene.formworks_settings.vertical_axis = axis
        outcome = bpy.ops.object.formworks_generate()
        assert outcome == {"FINISHED"}, (axis, outcome)
        assert len(bpy.context.scene.formworks_results) == 1

        result = bpy.context.scene.formworks_results[0]
        assert not result.error, result.error
        assert result.generated_object is not None
        assert result.generated_object.get("formworks_vertical_axis") == axis
        assert len(result.generated_object.data.vertices) > 100
        assert len(result.generated_object.data.polygons) > 100
        print(
            "FORMWORKS_AXIS",
            axis,
            f"mesh={result.mesh_volume:.12f}",
            f"inner={result.inner_volume:.12f}",
            f"target={result.target_volume:.12f}",
        )
        assert isclose(result.mesh_volume, expected_mesh_volume, rel_tol=1e-6), (
            result.mesh_volume,
            expected_mesh_volume,
        )
        assert isclose(
            result.target_volume,
            result.inner_volume - result.mesh_volume,
            rel_tol=1e-6,
        )
        if axis == "Z":
            assert isclose(result.inner_volume, expected_inner_z, rel_tol=1e-6)

        # The source bounding-box center must sit halfway up the canonical
        # cavity, and canonical +Z must follow the requested source-local axis.
        cavity_center_world = result.generated_object.matrix_world @ Vector(
            (0.0, 0.0, heights[axis] / 2.0)
        )
        assert (cavity_center_world - source.location).length < 1e-5
        generated_vertical = (
            result.generated_object.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))
        ).normalized()
        expected_vertical = (
            source.matrix_world.to_3x3() @ local_verticals[axis]
        ).normalized()
        assert generated_vertical.dot(expected_vertical) > 0.999999
        generated_objects.append(result.generated_object)

    assert len(set(generated_objects)) == 3

    # Regression: a model displayed as 58.7 x 12.6 x 38.5 mm in a metric,
    # Unit Scale 1 scene must receive millimeter-sized parameters, not meters.
    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene.unit_settings.scale_length = 1.0

    metric_source = create_box("MetricMold", (0.0587, 0.0126, 0.0385))
    metric_source.select_set(True)
    bpy.context.view_layer.objects.active = metric_source
    settings = scene.formworks_settings
    settings.parameter_units = "MILLIMETERS"
    settings.vertical_axis = "Z"

    outcome = bpy.ops.object.formworks_generate()
    assert outcome == {"FINISHED"}
    metric_result = scene.formworks_results[0]
    assert not metric_result.error, metric_result.error
    formwork_dimensions = metric_result.generated_object.dimensions
    assert max(formwork_dimensions) < 0.2, tuple(formwork_dimensions)
    assert isclose(formwork_dimensions.x, 0.0967, rel_tol=1e-5), tuple(
        formwork_dimensions
    )
    assert isclose(formwork_dimensions.y, 0.0506, rel_tol=1e-5), tuple(
        formwork_dimensions
    )
    assert isclose(formwork_dimensions.z, 0.0435, rel_tol=1e-5), tuple(
        formwork_dimensions
    )
    print(
        "FORMWORKS_METRIC_OK",
        "source_mm=58.7x12.6x38.5",
        "formwork_mm=" + "x".join(f"{value * 1000.0:.3f}" for value in formwork_dimensions),
    )

    # A lower upward-facing surface is hidden by the upper solid. Normal-only
    # shading misses that condition; the directional ray analysis must find it.
    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    undercut = scene.formworks_undercut
    undercut.directions.clear()
    stacked = create_stacked_boxes("StackedUndercut")
    stacked.select_set(True)
    bpy.context.view_layer.objects.active = stacked
    undercut.target_object = stacked
    undercut.length_units = "BLENDER_UNITS"
    undercut.minimum_draft_angle = 0.0
    undercut.sample_count = "1"
    undercut.detail_threshold = 0.0

    outcome = bpy.ops.object.formworks_undercut_add_direction(direction="POS_Z")
    assert outcome == {"FINISHED"}, outcome
    outcome = bpy.ops.object.formworks_undercut_analyze(scope="ACTIVE")
    assert outcome == {"FINISHED"}, outcome
    plus_z = undercut.directions[0]
    blocked_without_filter = plus_z.blocked_count
    assert blocked_without_filter > 0
    assert plus_z.accessible_count > 0

    # The upper obstruction is 0.2 BU thick. A 0.25 BU detail threshold accepts
    # that one localized thin obstruction and reports it as ignored detail.
    undercut.detail_threshold = 0.25
    outcome = bpy.ops.object.formworks_undercut_analyze(scope="ACTIVE")
    assert outcome == {"FINISHED"}, outcome
    assert plus_z.blocked_count < blocked_without_filter, (
        plus_z.blocked_count,
        blocked_without_filter,
    )
    assert plus_z.ignored_count > 0
    blocked_with_filter = plus_z.blocked_count

    outcome = bpy.ops.object.formworks_undercut_add_direction(direction="NEG_Z")
    assert outcome == {"FINISHED"}, outcome
    undercut.detail_threshold = 0.0
    outcome = bpy.ops.object.formworks_undercut_analyze(scope="SELECTED")
    assert outcome == {"FINISHED"}, outcome
    import importlib

    extension_package = undercut.__class__.__module__.rsplit(".", 1)[0]
    analysis_module = importlib.import_module(extension_package + ".undercut_analysis")
    overlay_module = importlib.import_module(extension_package + ".undercut_overlay")
    cache = analysis_module.scene_cache(scene)
    undercut.overlay_mode = "SELECTED_DIRECTIONS"
    combined_colors = overlay_module._triangle_colors(scene, cache, 1.0)
    assert len(combined_colors) == len(cache.triangles)
    releasable = {analysis_module.ACCESSIBLE, analysis_module.IGNORED_DETAIL}
    release_counts = [
        sum(cache.results[item.uuid].statuses[index] in releasable for item in undercut.directions)
        for index in range(len(cache.triangles))
    ]
    assert 1 in release_counts and 2 in release_counts, set(release_counts)
    print(
        "FORMWORKS_UNDERCUT_OK",
        f"blocked_raw={blocked_without_filter}",
        f"blocked_filtered={blocked_with_filter}",
        f"combined_counts={sorted(set(release_counts))}",
    )

    print(
        "FORMWORKS_SMOKE_OK",
        f"source_volume={expected_mesh_volume:.6f}",
        f"inner_z={expected_inner_z:.6f}",
        "axes=Z,X,Y",
    )


if __name__ == "__main__":
    main()
