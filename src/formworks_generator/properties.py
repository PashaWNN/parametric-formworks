"""Persistent Blender scene properties for inputs and latest results."""

from __future__ import annotations

from math import radians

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


def _mesh_object_poll(_self, candidate):
    return candidate.type == "MESH"


def _redraw_undercut_overlay(_self, context):
    from .undercut_overlay import invalidate_overlay

    invalidate_overlay()
    if context is None:
        return
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


class FORMWORKS_PG_settings(bpy.types.PropertyGroup):
    parameter_units: EnumProperty(
        name="Parameter Units",
        description="Units used by the formwork dimensions below",
        items=(
            (
                "MILLIMETERS",
                "Millimeters",
                "Interpret values as millimeters and convert using Scene Unit Scale",
            ),
            (
                "BLENDER_UNITS",
                "Blender Units",
                "Use values directly as Blender units for legacy unitless models",
            ),
        ),
        default="MILLIMETERS",
    )
    vertical_axis: EnumProperty(
        name="Vertical Axis",
        description="Source object's local axis used as the formwork height",
        items=(
            ("X", "X", "Use local X as vertical"),
            ("Y", "Y", "Use local Y as vertical"),
            ("Z", "Z", "Use local Z as vertical"),
        ),
        default="Z",
    )
    offset: FloatProperty(name="Inner Offset", default=8.0, min=0.0)
    height_offset: FloatProperty(name="Top Offset", default=5.0, min=0.0)
    corner_radius: FloatProperty(name="Corner Radius", default=5.0, min=0.0)
    thickness: FloatProperty(name="Wall Thickness", default=3.0, min=0.000001)
    connector_length: FloatProperty(name="Connector Length", default=8.0, min=0.0)
    stiffener_width: FloatProperty(name="Stiffener Width", default=3.0, min=0.0)
    stiffener_height: FloatProperty(name="Stiffener Height", default=3.0, min=0.0)
    mold_half_gap: FloatProperty(
        name="Mold Half Gap",
        description="Print-layout separation between the mirrored mold halves",
        default=5.0,
        min=0.0,
    )
    tessellation_tolerance: FloatProperty(
        name="Mesh Tolerance",
        description="Maximum linear deflection used to tessellate CAD faces",
        default=0.05,
        min=0.000001,
        soft_max=1.0,
    )


class FORMWORKS_PG_result(bpy.types.PropertyGroup):
    source_object: PointerProperty(name="Source", type=bpy.types.Object)
    generated_object: PointerProperty(name="Formwork", type=bpy.types.Object)
    source_name: StringProperty(name="Source Name")
    inner_volume: FloatProperty(name="Inner Volume", unit="VOLUME")
    mesh_volume: FloatProperty(name="Mesh Volume", unit="VOLUME")
    target_volume: FloatProperty(name="Target Volume", unit="VOLUME")
    is_manifold: BoolProperty(name="Source Is Manifold", default=True)
    error: StringProperty(name="Error")


class FORMWORKS_PG_undercut_direction(bpy.types.PropertyGroup):
    direction_object: PointerProperty(name="Arrow", type=bpy.types.Object)
    uuid: StringProperty(name="Direction ID")
    color: FloatVectorProperty(
        name="Color",
        subtype="COLOR",
        size=4,
        min=0.0,
        max=1.0,
        default=(0.1, 0.6, 1.0, 1.0),
        update=_redraw_undercut_overlay,
    )
    include_in_combined: BoolProperty(
        name="Include in Combined Overlay",
        description="Include this pull direction in the selected-directions overlay",
        default=True,
        update=_redraw_undercut_overlay,
    )
    analyzed: BoolProperty(name="Analyzed", default=False)
    accessible_count: IntProperty(name="Accessible", default=0, min=0)
    low_draft_count: IntProperty(name="Low Draft", default=0, min=0)
    blocked_count: IntProperty(name="Blocked", default=0, min=0)
    ignored_count: IntProperty(name="Ignored Detail", default=0, min=0)


class FORMWORKS_PG_undercut_settings(bpy.types.PropertyGroup):
    target_object: PointerProperty(
        name="Target",
        description="Mesh to analyze for directional mold release",
        type=bpy.types.Object,
        poll=_mesh_object_poll,
    )
    directions: CollectionProperty(type=FORMWORKS_PG_undercut_direction)
    active_direction_index: IntProperty(name="Active Direction", default=0, min=0)
    length_units: EnumProperty(
        name="Threshold Units",
        description="Units used by Ignore Details Below",
        items=(
            (
                "MILLIMETERS",
                "Millimeters",
                "Convert millimeters using the current Scene Unit Scale",
            ),
            (
                "BLENDER_UNITS",
                "Blender Units",
                "Use the entered threshold directly as Blender units",
            ),
        ),
        default="MILLIMETERS",
    )
    minimum_draft_angle: FloatProperty(
        name="Minimum Draft",
        description="Surfaces below this release angle are shown as low draft",
        subtype="ANGLE",
        default=radians(2.0),
        min=0.0,
        max=radians(45.0),
    )
    detail_threshold: FloatProperty(
        name="Ignore Details Below",
        description=(
            "Ignore thinner ray-crossing obstructions and isolated warning "
            "islands smaller than this physical feature size"
        ),
        default=0.5,
        min=0.0,
        soft_max=10.0,
    )
    sample_count: EnumProperty(
        name="Sampling",
        description="Number of visibility rays cast across every triangle",
        items=(
            ("1", "Fast", "Cast one ray from each triangle center"),
            ("4", "Balanced", "Cast four rays across each triangle"),
            ("7", "Detailed", "Cast seven rays across each triangle"),
        ),
        default="4",
    )
    blocked_sample_ratio: FloatProperty(
        name="Blocked Coverage",
        description="Fraction of triangle samples that must be blocked",
        subtype="FACTOR",
        default=0.25,
        min=0.0,
        max=1.0,
    )
    overlay_mode: EnumProperty(
        name="Overlay Mode",
        items=(
            (
                "ACTIVE_DIRECTION",
                "Active Direction",
                "Show accessibility for the active pull direction",
            ),
            (
                "SELECTED_DIRECTIONS",
                "Selected Directions",
                "Combine accessibility for every checked pull direction",
            ),
        ),
        default="ACTIVE_DIRECTION",
        update=_redraw_undercut_overlay,
    )
    overlay_enabled: BoolProperty(name="Show Overlay", default=True)
    overlay_opacity: FloatProperty(
        name="Opacity",
        subtype="FACTOR",
        default=0.72,
        min=0.05,
        max=1.0,
        update=_redraw_undercut_overlay,
    )
