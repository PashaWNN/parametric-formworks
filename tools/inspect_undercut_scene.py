"""Print saved undercut settings and scene mesh facts without changing the file."""

from __future__ import annotations

import bpy
from mathutils import Vector


def main() -> None:
    scene = bpy.context.scene
    print("INSPECT_FILE", bpy.data.filepath)
    print("INSPECT_SCENE", scene.name)
    settings = getattr(scene, "formworks_undercut", None)
    if settings is None:
        print("INSPECT_ADDON", "not registered")
        return

    target = settings.target_object
    print(
        "INSPECT_SETTINGS",
        f"target={target.name_full if target else None}",
        f"directions={len(settings.directions)}",
        f"active={settings.active_direction_index}",
        f"units={settings.length_units}",
        f"draft={settings.minimum_draft_angle}",
        f"threshold={settings.detail_threshold}",
        f"samples={settings.sample_count}",
        f"coverage={settings.blocked_sample_ratio}",
        f"overlay={settings.overlay_mode}",
    )
    for index, item in enumerate(settings.directions):
        arrow = item.direction_object
        vector = None
        if arrow is not None:
            vector = arrow.matrix_world.to_quaternion() @ Vector((0.0, 0.0, 1.0))
        print(
            "INSPECT_DIRECTION",
            index,
            f"name={item.name!r}",
            f"arrow={arrow.name_full if arrow else None}",
            f"vector={tuple(round(value, 7) for value in vector) if vector else None}",
            f"analyzed={item.analyzed}",
            f"combined={item.include_in_combined}",
            f"counts={item.accessible_count},{item.low_draft_count},"
            f"{item.blocked_count},{item.ignored_count}",
        )

    print("INSPECT_ACTIVE", bpy.context.view_layer.objects.active)
    print("INSPECT_SELECTED", [obj.name_full for obj in bpy.context.selected_objects])
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        marker = "TARGET" if obj == target else "MESH"
        print(
            "INSPECT_OBJECT",
            marker,
            f"name={obj.name_full!r}",
            f"verts={len(mesh.vertices)}",
            f"polys={len(mesh.polygons)}",
            f"dimensions={tuple(round(value, 7) for value in obj.dimensions)}",
            f"scale={tuple(round(value, 7) for value in obj.scale)}",
            f"modifiers={[modifier.type for modifier in obj.modifiers]}",
        )


if __name__ == "__main__":
    main()
