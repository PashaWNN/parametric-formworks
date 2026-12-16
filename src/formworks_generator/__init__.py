"""Blender extension entry point for Formworks Generator."""

from __future__ import annotations

try:
    import bpy
except ModuleNotFoundError:  # Allow Blender-independent core tests with regular Python.
    bpy = None


if bpy is not None:
    from bpy.props import CollectionProperty, IntProperty, PointerProperty

    from .operators import FORMWORKS_OT_generate
    from .properties import (
        FORMWORKS_PG_result,
        FORMWORKS_PG_settings,
        FORMWORKS_PG_undercut_direction,
        FORMWORKS_PG_undercut_settings,
    )
    from .ui import (
        FORMWORKS_UL_results,
        FORMWORKS_UL_undercut_directions,
        VIEW3D_PT_formworks_generator,
        VIEW3D_PT_formworks_undercut,
    )
    from .undercut_operators import (
        FORMWORKS_OT_undercut_add_direction,
        FORMWORKS_OT_undercut_analyze,
        FORMWORKS_OT_undercut_clear_analysis,
        FORMWORKS_OT_undercut_remove_direction,
        FORMWORKS_OT_undercut_reverse_direction,
        FORMWORKS_OT_undercut_select_direction,
    )
    from .undercut_analysis import clear_all_caches
    from .undercut_overlay import register_overlay, unregister_overlay

    _CLASSES = (
        FORMWORKS_PG_settings,
        FORMWORKS_PG_result,
        FORMWORKS_PG_undercut_direction,
        FORMWORKS_PG_undercut_settings,
        FORMWORKS_OT_generate,
        FORMWORKS_OT_undercut_add_direction,
        FORMWORKS_OT_undercut_remove_direction,
        FORMWORKS_OT_undercut_select_direction,
        FORMWORKS_OT_undercut_reverse_direction,
        FORMWORKS_OT_undercut_analyze,
        FORMWORKS_OT_undercut_clear_analysis,
        FORMWORKS_UL_results,
        FORMWORKS_UL_undercut_directions,
        VIEW3D_PT_formworks_generator,
        VIEW3D_PT_formworks_undercut,
    )
else:
    _CLASSES = ()


def register() -> None:
    if bpy is None:
        raise RuntimeError("Formworks Generator can only be registered inside Blender")
    for cls in _CLASSES:
        bpy.utils.register_class(cls)

    bpy.types.Scene.formworks_settings = PointerProperty(type=FORMWORKS_PG_settings)
    bpy.types.Scene.formworks_results = CollectionProperty(type=FORMWORKS_PG_result)
    bpy.types.Scene.formworks_result_index = IntProperty(default=0, min=0)
    bpy.types.Scene.formworks_undercut = PointerProperty(
        type=FORMWORKS_PG_undercut_settings
    )
    register_overlay()


def unregister() -> None:
    if bpy is None:
        return
    unregister_overlay()
    clear_all_caches()
    del bpy.types.Scene.formworks_undercut
    del bpy.types.Scene.formworks_result_index
    del bpy.types.Scene.formworks_results
    del bpy.types.Scene.formworks_settings

    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
