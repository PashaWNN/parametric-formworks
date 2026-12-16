"""Milestone A: independent projects, transformations, revisions, undo, persistence.

Run with --factory-startup --background --python-exit-code 1 --python THIS_FILE.
Pass -- --extension-zip ARCHIVE to test the exact packaged extension.
"""

from __future__ import annotations

import argparse
import importlib
from math import isclose, pi
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

import bpy
import bmesh
from mathutils import Vector


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extension-zip", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    temporary = tempfile.TemporaryDirectory(prefix="mold-workflow-test-")
    directory = Path(temporary.name)
    if args.extension_zip:
        package_dir = directory / "mold_workflow"
        package_dir.mkdir()
        with ZipFile(args.extension_zip) as archive:
            archive.extractall(package_dir)
        sys.path.insert(0, str(directory))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    addon = importlib.import_module("mold_workflow")
    addon.register()
    geometry = importlib.import_module("mold_workflow.geometry")
    state = importlib.import_module("mold_workflow.state")

    scene = bpy.context.scene
    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001

    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(12.0, -8.0, 6.0))
    source_a = bpy.context.object
    source_a.name = "Master A"
    source_a.rotation_euler = (0.2, -0.4, 0.3)
    source_a.scale = (-3.0, 2.0, 1.5)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=2.0, location=(-8.0, 2.0, 4.0))
    source_b = bpy.context.object
    source_b.name = "Master B"
    source_a.select_set(True)
    bpy.context.view_layer.update()
    original_hash = geometry.mesh_fingerprint(source_a.data)
    expected_world = [source_a.matrix_world @ vertex.co for vertex in source_a.data.vertices]

    assert bpy.ops.mwf.project_add() == {"FINISHED"}
    settings = scene.mold_workflow
    assert len(settings.projects) == 2
    index_a = next(index for index, project in enumerate(settings.projects) if project.source_object == source_a)
    index_b = next(index for index, project in enumerate(settings.projects) if project.source_object == source_b)
    project_a = settings.projects[index_a]
    project_b = settings.projects[index_b]
    assert project_a.uuid != project_b.uuid
    assert state.stage_status(project_a, "PREPARE") == "READY", project_a.stages["PREPARE"].reason
    assert state.stage_status(project_b, "PREPARE") == "READY", project_b.stages["PREPARE"].reason
    assert geometry.mesh_fingerprint(source_a.data) == original_hash
    snapshot = project_a.source_snapshot
    for expected, vertex in zip(expected_world, snapshot.data.vertices):
        actual = snapshot.matrix_world @ vertex.co
        assert (actual - expected).length < 2.0e-5, (tuple(actual), tuple(expected))
    bm = bmesh.new()
    bm.from_mesh(snapshot.data)
    assert isclose(bm.calc_volume(signed=True), 72.0, rel_tol=1.0e-5), bm.calc_volume(signed=True)
    bm.free()
    assert project_a.frame_object.matrix_world.to_3x3().determinant() > 0.999

    settings.active_project_index = index_a
    assert bpy.ops.mwf.direction_add(axis="POS_X") == {"FINISHED"}
    direction_a = project_a.directions[0]
    direction_a.name = "Left cheek"
    settings.active_project_index = index_b
    assert bpy.ops.mwf.direction_add(axis="POS_Z") == {"FINISHED"}
    project_b.directions[0].name = "Upward release"
    assert project_a.directions[0].name == "Left cheek"
    assert direction_a.uuid != project_b.directions[0].uuid

    # Named directions and selection do not invalidate geometric results.
    state.accept_stage(project_a, "ANALYZE", "Synthetic accepted result for invalidation test")
    direction_a.name = "Cheek / left"
    direction_a.selected = False
    bpy.context.view_layer.update()
    assert state.stage_status(project_a, "ANALYZE") == "READY"
    direction_a.vector = (0.0, 4.0, 0.0)
    bpy.context.view_layer.update()
    assert state.stage_status(project_a, "PREPARE") == "READY"
    assert state.stage_status(project_a, "ANALYZE") == "STALE"
    assert Vector(direction_a.vector).dot(Vector((0, 1, 0))) > 0.9999
    state.accept_stage(project_a, "ANALYZE", "Accepted before arrow rotation")
    direction_a.arrow_object.rotation_mode = "XYZ"
    direction_a.arrow_object.rotation_euler = (0, pi / 2, 0)
    bpy.context.view_layer.update()
    assert Vector(direction_a.vector).dot(Vector((1, 0, 0))) > 0.9999
    assert state.stage_status(project_a, "ANALYZE") == "STALE"

    # Reduction changes only the working copy. The full snapshot and source stay intact.
    settings.active_project_index = index_b
    project_b.working_ratio = 0.35
    assert bpy.ops.mwf.prepare() == {"FINISHED"}
    assert project_b.working_triangles < project_b.source_triangles * 0.6
    assert len(project_b.source_snapshot.data.vertices) == len(source_b.data.vertices)
    assert state.stage_status(project_b, "PREPARE") == "READY"

    # Duplicate both the mutable meshes and direction objects with new identities.
    settings.active_project_index = index_a
    project_a_id = project_a.uuid
    assert bpy.ops.mwf.project_duplicate() == {"FINISHED"}
    copied = state.active_project(scene)
    copied_id = copied.uuid
    assert copied_id != project_a_id
    assert copied.source_object == project_a.source_object
    assert copied.working_object.data != project_a.working_object.data
    assert copied.source_snapshot.data != project_a.source_snapshot.data
    assert copied.directions[0].uuid != project_a.directions[0].uuid
    assert copied.directions[0].arrow_object != project_a.directions[0].arrow_object
    copied.directions[0].name = "Independent copy"
    copied.working_object.data.vertices[0].co.x += 0.125
    assert copied.working_object.data.vertices[0].co.x != project_a.working_object.data.vertices[0].co.x

    # Same-count source edits are found by the fingerprint, independently of topology counts.
    source_a.data.vertices[0].co.z += 0.2
    source_a.data.update()
    bpy.context.view_layer.update()
    assert not geometry.verify_source(project_a, bpy.context)
    assert state.stage_status(project_a, "PREPARE") == "STALE"
    assert state.stage_status(project_b, "PREPARE") == "READY"
    assert not geometry.verify_source(copied, bpy.context)

    # A failed preparation must keep the accepted working objects.
    settings.active_project_index = index_b
    old_working = project_b.working_object
    old_snapshot = project_b.source_snapshot
    saved_source = project_b.source_object
    project_b.source_object = None
    try:
        geometry.prepare_working_copy(project_b, bpy.context)
        raise AssertionError("Missing source unexpectedly prepared")
    except ValueError:
        pass
    assert project_b.working_object == old_working and project_b.source_snapshot == old_snapshot
    project_b.source_object = saved_source
    assert bpy.ops.mwf.prepare() == {"FINISHED"}

    # Unit-scale edits alter physical meaning and invalidate existing preparation.
    scene.unit_settings.scale_length = 1.0
    bpy.context.view_layer.update()
    assert not geometry.verify_source(project_b, bpy.context)
    assert state.stage_status(project_b, "PREPARE") == "STALE"
    scene.unit_settings.scale_length = 0.001
    assert bpy.ops.mwf.prepare() == {"FINISHED"}
    assert isclose(project_b.lock_diameter_clearance_mm, 0.15, abs_tol=1.0e-7)

    # Persist identities, named directions, working data, and stale reasons.
    projects_before = [(p.uuid, p.name, [(d.uuid, d.name) for d in p.directions]) for p in settings.projects]
    filepath = str(directory / "foundation.blend")
    bpy.ops.wm.save_as_mainfile(filepath=filepath)
    bpy.ops.wm.open_mainfile(filepath=filepath)
    scene = bpy.context.scene
    settings = scene.mold_workflow
    projects_after = [(p.uuid, p.name, [(d.uuid, d.name) for d in p.directions]) for p in settings.projects]
    assert projects_before == projects_after
    assert state.stage_status(state.find_project(scene, project_a_id), "PREPARE") == "STALE"
    assert state.find_project(scene, copied_id).directions[0].name == "Independent copy"

    # Undo restores authoring state and IDs; re-fetch RNA references after each undo.
    bpy.context.preferences.edit.use_global_undo = True
    settings.active_project_index = index_b
    bpy.ops.ed.undo_push(message="Before direction")
    before_count = len(state.active_project(scene).directions)
    assert bpy.ops.mwf.direction_add(axis="NEG_Z") == {"FINISHED"}
    added_uuid = state.active_project(scene).directions[-1].uuid
    bpy.ops.ed.undo_push(message="After direction")
    assert bpy.ops.ed.undo() == {"FINISHED"}
    scene = bpy.context.scene
    assert len(state.active_project(scene).directions) == before_count
    assert bpy.ops.ed.redo() == {"FINISHED"}
    scene = bpy.context.scene
    assert state.active_project(scene).directions[-1].uuid == added_uuid

    # Removing a project leaves its original master and unrelated objects intact.
    project = state.active_project(scene)
    source_name = project.source_object.name
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    unrelated = bpy.context.object
    unrelated_name = unrelated.name
    project.owned_collection.objects.link(unrelated)
    assert bpy.ops.mwf.project_remove() == {"FINISHED"}
    assert source_name in bpy.data.objects
    assert unrelated_name in bpy.data.objects
    assert bpy.data.objects[unrelated_name].users_collection
    assert state.find_project(scene, project_a_id) is not None

    addon.unregister()
    addon.register()
    assert hasattr(bpy.types.Scene, "mold_workflow")
    addon.unregister()
    print("MOLD_WORKFLOW_FOUNDATION_OK projects=independent transforms=mirrored units=verified persistence=verified undo=verified", flush=True)
    temporary.cleanup()


if __name__ == "__main__":
    main()
