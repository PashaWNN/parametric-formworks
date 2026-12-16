"""Fast headless Blender smoke test focused on directional undercut analysis."""

from __future__ import annotations

import importlib

import bpy


def create_stacked_boxes(name: str, boxes=((-0.1, 0.1), (0.2, 0.1))):
    vertices = []
    faces = []
    for center_z, half_height in boxes:
        x, y, z = 1.0, 1.0, half_height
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
    assert hasattr(bpy.types.Scene, "formworks_undercut")
    assert not hasattr(bpy.types, "FORMWORKS_OT_undercut_auto_assign")
    assert not hasattr(bpy.types, "FORMWORKS_OT_undercut_assign_region")
    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    scene = bpy.context.scene
    settings = scene.formworks_undercut
    assert not hasattr(settings, "region_grow_angle")
    assert not hasattr(settings, "view_mode")
    settings.directions.clear()
    target = create_stacked_boxes("DirectionalUndercut")
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    settings.target_object = target
    settings.length_units = "BLENDER_UNITS"
    settings.minimum_draft_angle = 0.0
    settings.sample_count = "1"

    settings.detail_threshold = 0.0
    assert bpy.ops.object.formworks_undercut_add_direction(direction="POS_Z") == {
        "FINISHED"
    }
    assert bpy.ops.object.formworks_undercut_analyze(scope="ACTIVE") == {"FINISHED"}
    plus_z = settings.directions[0]
    raw_blocked = plus_z.blocked_count
    assert raw_blocked == 2, raw_blocked

    settings.detail_threshold = 0.25
    assert bpy.ops.object.formworks_undercut_analyze(scope="ACTIVE") == {"FINISHED"}
    filtered_blocked = plus_z.blocked_count
    assert filtered_blocked == 0, (raw_blocked, filtered_blocked)

    # Regression: accepting one thin obstruction must not make a repeatedly
    # overlapping ray green when it enters another thin shell farther along.
    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    settings.directions.clear()
    target = create_stacked_boxes(
        "RepeatedDirectionalUndercut",
        ((-0.1, 0.1), (0.1, 0.025), (0.3, 0.025)),
    )
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    settings.target_object = target
    settings.detail_threshold = 0.1
    assert bpy.ops.object.formworks_undercut_add_direction(direction="POS_Z") == {
        "FINISHED"
    }
    assert bpy.ops.object.formworks_undercut_analyze(scope="ACTIVE") == {"FINISHED"}
    repeated_blocked = settings.directions[0].blocked_count
    assert repeated_blocked == 2, repeated_blocked

    assert bpy.ops.object.formworks_undercut_add_direction(direction="NEG_Z") == {
        "FINISHED"
    }
    settings.detail_threshold = 0.0
    assert bpy.ops.object.formworks_undercut_analyze(scope="SELECTED") == {"FINISHED"}

    extension_package = settings.__class__.__module__.rsplit(".", 1)[0]
    analysis_module = importlib.import_module(extension_package + ".undercut_analysis")
    overlay_module = importlib.import_module(extension_package + ".undercut_overlay")
    cache = analysis_module.scene_cache(scene)
    settings.overlay_mode = "SELECTED_DIRECTIONS"
    colors = overlay_module._triangle_colors(scene, cache, 1.0)
    assert len(colors) == len(cache.triangles)
    releasable = {analysis_module.ACCESSIBLE, analysis_module.IGNORED_DETAIL}
    release_counts = [
        sum(cache.results[item.uuid].statuses[index] in releasable for item in settings.directions)
        for index in range(len(cache.triangles))
    ]
    assert 1 in release_counts and 2 in release_counts, set(release_counts)
    print(
        "FORMWORKS_UNDERCUT_SMOKE_OK",
        f"blocked_raw={raw_blocked}",
        f"blocked_filtered={filtered_blocked}",
        f"blocked_repeated={repeated_blocked}",
        f"combined_counts={sorted(set(release_counts))}",
    )


if __name__ == "__main__":
    main()
