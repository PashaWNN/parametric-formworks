"""Non-destructive GPU viewport overlay for undercut results."""

from __future__ import annotations

import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from .undercut_analysis import scene_cache
from .undercut_logic import (
    ACCESSIBLE,
    BLOCKED,
    IGNORED_DETAIL,
    LOW_DRAFT,
    combined_accessibility_color,
)


_DRAW_HANDLE = None
_BATCH_KEY = None
_BATCH = None
_SHADER = None

_STATUS_COLORS = {
    ACCESSIBLE: (0.08, 0.78, 0.30),
    LOW_DRAFT: (1.00, 0.63, 0.03),
    BLOCKED: (0.92, 0.04, 0.06),
    IGNORED_DETAIL: (0.08, 0.65, 0.85),
}


def invalidate_overlay() -> None:
    global _BATCH_KEY, _BATCH
    _BATCH_KEY = None
    _BATCH = None


def _triangle_colors(scene, cache, opacity: float):
    settings = scene.formworks_undercut
    directions = settings.directions
    if settings.overlay_mode == "ACTIVE_DIRECTION":
        if not directions:
            return [(0.35, 0.35, 0.35, opacity)] * len(cache.triangles)
        index = min(settings.active_direction_index, len(directions) - 1)
        result = cache.results.get(directions[index].uuid)
        if result is None:
            return [(0.35, 0.35, 0.35, opacity)] * len(cache.triangles)
        return [(*_STATUS_COLORS[status], opacity) for status in result.statuses]

    selected = [
        (item, cache.results.get(item.uuid))
        for item in directions
        if item.include_in_combined
    ]
    analyzed = [(item, result) for item, result in selected if result is not None]
    if not analyzed:
        return [(0.35, 0.35, 0.35, opacity)] * len(cache.triangles)

    direction_colors = [item.color[:3] for item, _result in analyzed]
    colors = []
    for triangle in range(len(cache.triangles)):
        statuses = [result.statuses[triangle] for _item, result in analyzed]
        color = combined_accessibility_color(
            statuses,
            direction_colors,
            _STATUS_COLORS[BLOCKED],
        )
        colors.append((*color, opacity))
    return colors


def _build_batch(scene, cache):
    global _SHADER
    if _SHADER is None:
        _SHADER = gpu.shader.from_builtin("SMOOTH_COLOR")

    opacity = scene.formworks_undercut.overlay_opacity
    triangle_colors = _triangle_colors(scene, cache, opacity)
    offset = cache.bounds_diagonal * 2.0e-6
    positions = []
    colors = []
    for triangle_index, triangle in enumerate(cache.triangles):
        normal = Vector(cache.normals[triangle_index]) * offset
        color = triangle_colors[triangle_index]
        for vertex_index in triangle:
            positions.append(Vector(cache.vertices[vertex_index]) + normal)
            colors.append(color)
    return batch_for_shader(
        _SHADER,
        "TRIS",
        {"pos": positions, "color": colors},
    )


def _draw_overlay() -> None:
    global _BATCH_KEY, _BATCH
    scene = bpy.context.scene
    settings = getattr(scene, "formworks_undercut", None)
    if settings is None or not settings.overlay_enabled:
        return
    cache = scene_cache(scene)
    if cache is None:
        return

    key = (
        scene.as_pointer(),
        cache.revision,
        settings.overlay_mode,
        settings.active_direction_index,
        round(settings.overlay_opacity, 4),
        tuple(
            (
                item.include_in_combined,
                tuple(round(component, 4) for component in item.color),
            )
            for item in settings.directions
        ),
    )
    if _BATCH is None or key != _BATCH_KEY:
        _BATCH = _build_batch(scene, cache)
        _BATCH_KEY = key

    gpu.state.blend_set("ALPHA")
    gpu.state.depth_test_set("LESS_EQUAL")
    try:
        _SHADER.bind()
        _BATCH.draw(_SHADER)
    finally:
        gpu.state.depth_test_set("NONE")
        gpu.state.blend_set("NONE")


def register_overlay() -> None:
    global _DRAW_HANDLE
    if _DRAW_HANDLE is None:
        _DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(
            _draw_overlay, (), "WINDOW", "POST_VIEW"
        )


def unregister_overlay() -> None:
    global _DRAW_HANDLE, _BATCH, _BATCH_KEY, _SHADER
    if _DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_DRAW_HANDLE, "WINDOW")
        _DRAW_HANDLE = None
    _BATCH = None
    _BATCH_KEY = None
    _SHADER = None
