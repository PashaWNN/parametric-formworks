"""Mold Workflow: a fresh extension, isolated from Formworks Generator."""

from __future__ import annotations

try:
    import bpy
except ModuleNotFoundError:
    bpy = None

if bpy is not None:
    from bpy.props import PointerProperty

    from .handlers import register_handlers, unregister_handlers
    from .operators import (
        MWF_OT_direction_add,
        MWF_OT_direction_remove,
        MWF_OT_prepare,
        MWF_OT_project_add,
        MWF_OT_project_duplicate,
        MWF_OT_project_remove,
        MWF_OT_select_object,
        MWF_OT_verify,
    )
    from .properties import MWF_PG_direction, MWF_PG_project, MWF_PG_settings, MWF_PG_stage
    from .ui import MWF_UL_directions, MWF_UL_projects, VIEW3D_PT_mold_workflow

    CLASSES = (
        MWF_PG_stage, MWF_PG_direction, MWF_PG_project, MWF_PG_settings,
        MWF_OT_project_add, MWF_OT_prepare, MWF_OT_verify,
        MWF_OT_project_duplicate, MWF_OT_project_remove, MWF_OT_select_object,
        MWF_OT_direction_add, MWF_OT_direction_remove,
        MWF_UL_projects, MWF_UL_directions, VIEW3D_PT_mold_workflow,
    )
else:
    CLASSES = ()


def register():
    if bpy is None:
        raise RuntimeError("Mold Workflow must be registered inside Blender")
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mold_workflow = PointerProperty(type=MWF_PG_settings)
    register_handlers()


def unregister():
    if bpy is None:
        return
    unregister_handlers()
    if hasattr(bpy.types.Scene, "mold_workflow"):
        del bpy.types.Scene.mold_workflow
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
