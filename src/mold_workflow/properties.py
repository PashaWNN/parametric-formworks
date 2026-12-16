"""Project-owned Blender authoring state for milestone A."""

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from mathutils import Vector

from .core import SCHEMA_VERSION, STAGES, STAGE_LABELS, normalized_vector
from .state import callbacks_suspended, find_project, invalidate, transaction


def _source_poll(_self, obj):
    return obj.type == "MESH" and not obj.get("mwf_owner")


def _source_changed(project, _context):
    if not callbacks_suspended() and project.uuid:
        invalidate(project, "SOURCE", "Source object changed; prepare a new working copy")


def _resolution_changed(project, _context):
    if not callbacks_suspended() and project.uuid:
        invalidate(project, "SOURCE", "Working resolution changed; rebuild the working copy")


def _vector_changed(item, _context):
    if callbacks_suspended():
        return
    project = find_project(item.id_data, item.project_uuid)
    if project is None:
        return
    try:
        vector = normalized_vector(item.vector)
    except ValueError:
        item.validation_message = "Direction cannot be zero"
        invalidate(project, "DIRECTION", "A direction has an invalid vector")
        return
    with transaction():
        item.vector = vector
        item.validation_message = ""
        item.revision += 1
        if item.arrow_object:
            arrow = item.arrow_object
            arrow.rotation_mode = "QUATERNION"
            arrow.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(vector))
            arrow["mwf_direction_signature"] = tuple(vector)
    invalidate(project, "DIRECTION", f"Direction '{item.name}' changed")


class MWF_PG_stage(bpy.types.PropertyGroup):
    has_result: BoolProperty(default=False)
    dirty: BoolProperty(default=True)
    input_revision: IntProperty(default=1, min=1)
    result_revision: IntProperty(default=0, min=0)
    reason: StringProperty(default="Not generated yet")


class MWF_PG_direction(bpy.types.PropertyGroup):
    uuid: StringProperty()
    project_uuid: StringProperty()
    arrow_object: PointerProperty(type=bpy.types.Object)
    vector: FloatVectorProperty(
        name="Model Direction",
        description="Pull vector in the project's model frame; rotate the arrow or edit these values",
        size=3,
        default=(0.0, 0.0, 1.0),
        update=_vector_changed,
    )
    selected: BoolProperty(name="Include", description="Include in future combined analysis", default=True)
    revision: IntProperty(default=1, min=1)
    validation_message: StringProperty()


class MWF_PG_project(bpy.types.PropertyGroup):
    uuid: StringProperty()
    schema_version: IntProperty(default=SCHEMA_VERSION)
    revision: IntProperty(default=1, min=1)
    source_object: PointerProperty(name="Source", type=bpy.types.Object, poll=_source_poll, update=_source_changed)
    source_snapshot: PointerProperty(type=bpy.types.Object)
    working_object: PointerProperty(type=bpy.types.Object)
    frame_object: PointerProperty(type=bpy.types.Object)
    owned_collection: PointerProperty(type=bpy.types.Collection)
    working_ratio: FloatProperty(
        name="Working Resolution",
        description="Fraction of evaluated triangles retained in the working copy; full source snapshot is preserved",
        default=1.0,
        min=0.01,
        max=1.0,
        subtype="FACTOR",
        update=_resolution_changed,
    )
    prepared_scale_length: FloatProperty(default=1.0, min=1.0e-9)
    source_fingerprint: StringProperty()
    source_matrix_signature: StringProperty()
    source_triangles: IntProperty(default=0, min=0)
    working_triangles: IntProperty(default=0, min=0)
    validation_message: StringProperty()
    directions: CollectionProperty(type=MWF_PG_direction)
    active_direction_index: IntProperty(default=0, min=0)
    stages: CollectionProperty(type=MWF_PG_stage)
    active_stage: EnumProperty(
        name="Stage",
        items=tuple((key, STAGE_LABELS[key], STAGE_LABELS[key]) for key in STAGES),
        default="PREPARE",
    )
    lock_diameter_clearance_mm: FloatProperty(
        name="Diameter Clearance (mm)",
        description="Full hole-minus-pin diameter difference; radial clearance is half this value",
        default=0.15,
        min=0.0,
    )


class MWF_PG_settings(bpy.types.PropertyGroup):
    projects: CollectionProperty(type=MWF_PG_project)
    active_project_index: IntProperty(default=0, min=0)
