"""Lightweight dependency notifications; full geometry hashing stays explicit."""

from __future__ import annotations

import bpy
from bpy.app.handlers import persistent
from mathutils import Vector

from .core import normalized_vector
from .geometry import matrix_signature
from .state import callbacks_suspended, invalidate, transaction


@persistent
def dependency_update(scene, depsgraph):
    if callbacks_suspended() or not hasattr(scene, "mold_workflow"):
        return
    updates = tuple(depsgraph.updates)
    geometry_ids = {
        update.id.original.as_pointer()
        for update in updates
        if update.is_updated_geometry
    }
    for project in scene.mold_workflow.projects:
        source = project.source_object
        if project.source_fingerprint:
            if source is None:
                invalidate(project, "SOURCE", "Source object is missing")
            else:
                source_changed = (
                    source.as_pointer() in geometry_ids
                    or (source.data and source.data.as_pointer() in geometry_ids)
                )
                transformed = matrix_signature(source.matrix_world) != project.source_matrix_signature
                if source_changed or transformed:
                    invalidate(project, "SOURCE", "Source geometry or transform changed; rebuild working copy")
            if abs(scene.unit_settings.scale_length - project.prepared_scale_length) > 1.0e-12:
                invalidate(project, "UNITS", "Scene Unit Scale changed; rebuild working copy")
            if project.working_object is None or project.source_snapshot is None:
                invalidate(project, "SOURCE", "Prepared geometry is missing; rebuild working copy")
            if project.frame_object is None or project.owned_collection is None:
                invalidate(project, "SOURCE", "Project frame or collection is missing")

        working = project.working_object
        if working and (
            working.as_pointer() in geometry_ids or working.data.as_pointer() in geometry_ids
        ):
            invalidate(project, "WORKING", "Working geometry changed")

        for direction in project.directions:
            arrow = direction.arrow_object
            if arrow is None:
                if direction.validation_message != "Arrow is missing":
                    direction.validation_message = "Arrow is missing"
                    invalidate(project, "DIRECTION", "A direction arrow is missing")
                continue
            vector = arrow.matrix_basis.to_quaternion() @ Vector((0, 0, 1))
            vector = normalized_vector(vector)
            if Vector(vector).dot(Vector(direction.vector)) < 1.0 - 1.0e-7:
                with transaction():
                    direction.vector = vector
                    direction.revision += 1
                    direction.validation_message = ""
                invalidate(project, "DIRECTION", f"Direction '{direction.name}' rotated")


@persistent
def loaded(_unused):
    # Stage outputs are persistent authoring data. Runtime caches introduced by
    # later milestones must be rebuilt rather than persisted as pointer keys.
    for scene in bpy.data.scenes:
        if not hasattr(scene, "mold_workflow"):
            continue
        for project in scene.mold_workflow.projects:
            if project.source_fingerprint and project.source_object is None:
                invalidate(project, "SOURCE", "Source object is missing")


def register_handlers():
    if dependency_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(dependency_update)
    if loaded not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(loaded)


def unregister_handlers():
    for handler_list, callback in (
        (bpy.app.handlers.depsgraph_update_post, dependency_update),
        (bpy.app.handlers.load_post, loaded),
    ):
        if callback in handler_list:
            handler_list.remove(callback)
