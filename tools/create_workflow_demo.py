"""Create a small milestone-A review file using the installed new extension."""

from __future__ import annotations

from pathlib import Path
import sys

import bpy


def main():
    output = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    if not hasattr(bpy.types.Scene, "mold_workflow"):
        raise RuntimeError("Enable the Mold Workflow extension before creating its demo")
    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = "MILLIMETERS"

    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=12.0, location=(-22, 0, 15))
    first = bpy.context.object
    first.name = "Rounded master"
    first.scale = (0.8, 1.1, 1.3)
    bpy.ops.mesh.primitive_cube_add(size=20.0, location=(22, 0, 10))
    second = bpy.context.object
    second.name = "Mirrored master"
    second.scale = (-0.8, 1.0, 0.65)
    second.rotation_euler = (0, 0, 0.25)
    first.select_set(True)
    bpy.ops.mwf.project_add()
    settings = scene.mold_workflow
    for index, project in enumerate(settings.projects):
        settings.active_project_index = index
        project.working_ratio = 0.4 if project.source_object == first else 1.0
        bpy.ops.mwf.prepare()
        for axis, label in (("POS_X", "Release toward right"), ("NEG_X", "Release toward left"), ("POS_Z", "Lift upward")):
            bpy.ops.mwf.direction_add(axis=axis)
            project.directions[-1].name = label
        project.source_object.hide_set(True)
    settings.active_project_index = 0
    bpy.ops.mwf.select_object(role="WORKING")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.show_region_ui = True
                area.spaces.active.region_3d.view_location = (0, 0, 15)
                area.spaces.active.region_3d.view_distance = 100
                area.spaces.active.clip_end = 10000
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    print(f"MOLD_WORKFLOW_DEMO {output}", flush=True)


if __name__ == "__main__":
    main()
