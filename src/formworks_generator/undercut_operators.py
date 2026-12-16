"""Operators for direction management and undercut analysis."""

from __future__ import annotations

from uuid import uuid4

import bpy
from bpy.props import EnumProperty
from mathutils import Vector

from .undercut_analysis import (
    analyze_direction,
    build_cache,
    clear_scene_cache,
)
from .undercut_overlay import invalidate_overlay


_DIRECTION_VECTORS = {
    "POS_X": Vector((1.0, 0.0, 0.0)),
    "NEG_X": Vector((-1.0, 0.0, 0.0)),
    "POS_Y": Vector((0.0, 1.0, 0.0)),
    "NEG_Y": Vector((0.0, -1.0, 0.0)),
    "POS_Z": Vector((0.0, 0.0, 1.0)),
    "NEG_Z": Vector((0.0, 0.0, -1.0)),
}

_DIRECTION_LABELS = {
    "POS_X": "+X",
    "NEG_X": "−X",
    "POS_Y": "+Y",
    "NEG_Y": "−Y",
    "POS_Z": "+Z",
    "NEG_Z": "−Z",
    "VIEW": "View",
}

_PALETTE = (
    (0.10, 0.55, 1.00, 1.0),
    (1.00, 0.28, 0.12, 1.0),
    (0.20, 0.80, 0.28, 1.0),
    (0.72, 0.24, 0.95, 1.0),
    (1.00, 0.72, 0.05, 1.0),
    (0.05, 0.82, 0.78, 1.0),
    (0.95, 0.25, 0.62, 1.0),
    (0.55, 0.70, 0.12, 1.0),
)


def _target_from_context(context):
    settings = context.scene.formworks_undercut
    target = settings.target_object
    if target is None and context.active_object and context.active_object.type == "MESH":
        target = context.active_object
        settings.target_object = target
    return target


def _world_bounds_center_and_size(target):
    corners = [target.matrix_world @ Vector(corner) for corner in target.bound_box]
    center = sum(corners, Vector((0.0, 0.0, 0.0))) / len(corners)
    minimum = Vector((min(corner[i] for corner in corners) for i in range(3)))
    maximum = Vector((max(corner[i] for corner in corners) for i in range(3)))
    return center, max((maximum - minimum).length * 0.22, 0.01)


def _mark_directions_stale(settings):
    for item in settings.directions:
        item.analyzed = False
        item.accessible_count = 0
        item.low_draft_count = 0
        item.blocked_count = 0
        item.ignored_count = 0


class FORMWORKS_OT_undercut_add_direction(bpy.types.Operator):
    bl_idname = "object.formworks_undercut_add_direction"
    bl_label = "Add Pull Direction"
    bl_description = "Create an arrow whose local Z axis defines a mold pull direction"
    bl_options = {"REGISTER", "UNDO"}

    direction: EnumProperty(
        items=(
            ("POS_X", "+X", "World +X"),
            ("NEG_X", "−X", "World −X"),
            ("POS_Y", "+Y", "World +Y"),
            ("NEG_Y", "−Y", "World −Y"),
            ("POS_Z", "+Z", "World +Z"),
            ("NEG_Z", "−Z", "World −Z"),
            ("VIEW", "From View", "Point from the target toward the current view"),
        ),
        default="POS_Z",
    )

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        settings = context.scene.formworks_undercut
        target = _target_from_context(context)
        if target is None or target.type != "MESH":
            self.report({"ERROR"}, "Choose a mesh target first")
            return {"CANCELLED"}

        if self.direction == "VIEW":
            region_3d = getattr(context.space_data, "region_3d", None)
            if region_3d is None:
                self.report({"ERROR"}, "From View must be used in a 3D View")
                return {"CANCELLED"}
            vector = region_3d.view_rotation @ Vector((0.0, 0.0, 1.0))
        else:
            vector = _DIRECTION_VECTORS[self.direction]

        center, display_size = _world_bounds_center_and_size(target)
        item = settings.directions.add()
        item.uuid = uuid4().hex
        item.name = f"Pull {_DIRECTION_LABELS[self.direction]} {len(settings.directions)}"
        item.color = _PALETTE[(len(settings.directions) - 1) % len(_PALETTE)]
        item.include_in_combined = True

        arrow = bpy.data.objects.new(f"{target.name}_Pull_{len(settings.directions)}", None)
        arrow.empty_display_type = "SINGLE_ARROW"
        arrow.empty_display_size = display_size
        arrow.location = center
        arrow.rotation_mode = "QUATERNION"
        arrow.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(
            vector.normalized()
        )
        arrow.show_in_front = True
        arrow.color = item.color
        arrow["formworks_undercut_direction"] = item.uuid
        arrow["formworks_undercut_target"] = target.name_full
        collection = target.users_collection[0] if target.users_collection else context.collection
        collection.objects.link(arrow)
        item.direction_object = arrow
        settings.active_direction_index = len(settings.directions) - 1
        invalidate_overlay()
        self.report({"INFO"}, f"Added {item.name}; rotate its arrow to adjust")
        return {"FINISHED"}


class FORMWORKS_OT_undercut_remove_direction(bpy.types.Operator):
    bl_idname = "object.formworks_undercut_remove_direction"
    bl_label = "Remove Pull Direction"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        settings = context.scene.formworks_undercut
        if not settings.directions:
            return {"CANCELLED"}
        index = min(settings.active_direction_index, len(settings.directions) - 1)
        arrow = settings.directions[index].direction_object
        settings.directions.remove(index)
        settings.active_direction_index = max(0, min(index, len(settings.directions) - 1))
        if arrow is not None:
            bpy.data.objects.remove(arrow, do_unlink=True)
        _mark_directions_stale(settings)
        clear_scene_cache(context.scene)
        invalidate_overlay()
        return {"FINISHED"}


class FORMWORKS_OT_undercut_select_direction(bpy.types.Operator):
    bl_idname = "object.formworks_undercut_select_direction"
    bl_label = "Select Pull Arrow"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        settings = context.scene.formworks_undercut
        if not settings.directions:
            return {"CANCELLED"}
        item = settings.directions[
            min(settings.active_direction_index, len(settings.directions) - 1)
        ]
        if item.direction_object is None:
            self.report({"ERROR"}, "The active direction arrow is missing")
            return {"CANCELLED"}
        bpy.ops.object.select_all(action="DESELECT")
        item.direction_object.select_set(True)
        context.view_layer.objects.active = item.direction_object
        return {"FINISHED"}


class FORMWORKS_OT_undercut_reverse_direction(bpy.types.Operator):
    bl_idname = "object.formworks_undercut_reverse_direction"
    bl_label = "Reverse Pull Direction"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        settings = context.scene.formworks_undercut
        if not settings.directions:
            return {"CANCELLED"}
        item = settings.directions[
            min(settings.active_direction_index, len(settings.directions) - 1)
        ]
        arrow = item.direction_object
        if arrow is None:
            self.report({"ERROR"}, "The active direction arrow is missing")
            return {"CANCELLED"}
        vector = -(arrow.matrix_world.to_quaternion() @ Vector((0.0, 0.0, 1.0)))
        arrow.rotation_mode = "QUATERNION"
        arrow.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(vector)
        _mark_directions_stale(settings)
        clear_scene_cache(context.scene)
        invalidate_overlay()
        return {"FINISHED"}


class FORMWORKS_OT_undercut_analyze(bpy.types.Operator):
    bl_idname = "object.formworks_undercut_analyze"
    bl_label = "Analyze Undercuts"
    bl_description = "Cast directional visibility rays and evaluate draft angles"
    bl_options = {"REGISTER"}

    scope: EnumProperty(
        items=(
            ("ACTIVE", "Active", "Analyze only the active direction"),
            (
                "SELECTED",
                "Selected",
                "Analyze every direction checked for the combined overlay",
            ),
            ("ALL", "All", "Analyze every direction"),
        ),
        default="ALL",
    )

    def execute(self, context):
        scene = context.scene
        settings = scene.formworks_undercut
        target = _target_from_context(context)
        if target is None or target.type != "MESH":
            self.report({"ERROR"}, "Choose a mesh target first")
            return {"CANCELLED"}
        if not settings.directions:
            self.report({"ERROR"}, "Add at least one pull direction")
            return {"CANCELLED"}

        try:
            # Always rebuild so target edits and modifiers are reflected.
            cache = build_cache(scene, target, context.evaluated_depsgraph_get())
            _mark_directions_stale(settings)
            if self.scope == "ACTIVE":
                items = [
                    settings.directions[
                        min(settings.active_direction_index, len(settings.directions) - 1)
                    ]
                ]
            elif self.scope == "SELECTED":
                items = [
                    item for item in settings.directions if item.include_in_combined
                ]
                if not items:
                    raise ValueError("Check at least one pull direction")
            else:
                items = list(settings.directions)
            for item in items:
                analyze_direction(cache, item, settings, scene)
            invalidate_overlay()
        except (ValueError, RuntimeError) as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

        self.report(
            {"INFO"},
            f"Analyzed {len(cache.triangles):,} triangles in {len(items)} direction(s)",
        )
        return {"FINISHED"}


class FORMWORKS_OT_undercut_clear_analysis(bpy.types.Operator):
    bl_idname = "object.formworks_undercut_clear_analysis"
    bl_label = "Clear Analysis"
    bl_options = {"REGISTER"}

    def execute(self, context):
        _mark_directions_stale(context.scene.formworks_undercut)
        clear_scene_cache(context.scene)
        invalidate_overlay()
        return {"FINISHED"}
