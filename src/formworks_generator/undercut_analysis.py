"""Geometry extraction, BVH ray analysis, and cached undercut results."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import sin
from typing import Sequence

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from .undercut_logic import (
    ACCESSIBLE,
    BLOCKED,
    IGNORED_DETAIL,
    LOW_DRAFT,
    filter_small_warning_components,
    status_counts,
)
from .units import parameter_length_scale


_SAMPLE_BARYCENTRICS = {
    "1": ((1 / 3, 1 / 3, 1 / 3),),
    "4": (
        (1 / 3, 1 / 3, 1 / 3),
        (0.70, 0.15, 0.15),
        (0.15, 0.70, 0.15),
        (0.15, 0.15, 0.70),
    ),
    "7": (
        (1 / 3, 1 / 3, 1 / 3),
        (0.76, 0.12, 0.12),
        (0.12, 0.76, 0.12),
        (0.12, 0.12, 0.76),
        (0.48, 0.48, 0.04),
        (0.48, 0.04, 0.48),
        (0.04, 0.48, 0.48),
    ),
}

_RAY_CLEAR = 0
_RAY_IGNORED = 1
_RAY_BLOCKED = 2


@dataclass
class DirectionResult:
    statuses: list[int]
    vector: tuple[float, float, float]


@dataclass
class UndercutCache:
    target_name: str
    target_pointer: int
    vertices: list[tuple[float, float, float]]
    triangles: list[tuple[int, int, int]]
    normals: list[tuple[float, float, float]]
    areas: list[float]
    adjacency: list[tuple[int, ...]]
    bounds_diagonal: float
    bvh: BVHTree
    results: dict[str, DirectionResult] = field(default_factory=dict)
    revision: int = 0


_SCENE_CACHES: dict[int, UndercutCache] = {}


def scene_cache(scene: bpy.types.Scene) -> UndercutCache | None:
    return _SCENE_CACHES.get(scene.as_pointer())


def clear_scene_cache(scene: bpy.types.Scene) -> None:
    _SCENE_CACHES.pop(scene.as_pointer(), None)
    _tag_redraw()


def clear_all_caches() -> None:
    _SCENE_CACHES.clear()


def _tag_redraw() -> None:
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def _make_adjacency(triangles: Sequence[Sequence[int]]) -> list[tuple[int, ...]]:
    neighbors = [set() for _ in triangles]
    edge_owner: dict[tuple[int, int], int] = {}
    for triangle_index, triangle in enumerate(triangles):
        for first, second in (
            (triangle[0], triangle[1]),
            (triangle[1], triangle[2]),
            (triangle[2], triangle[0]),
        ):
            edge = (first, second) if first < second else (second, first)
            other = edge_owner.get(edge)
            if other is None:
                edge_owner[edge] = triangle_index
            else:
                neighbors[triangle_index].add(other)
                neighbors[other].add(triangle_index)
    return [tuple(sorted(values)) for values in neighbors]


def build_cache(
    scene: bpy.types.Scene,
    target: bpy.types.Object,
    depsgraph: bpy.types.Depsgraph,
) -> UndercutCache:
    """Build a world-space evaluated triangle mesh and acceleration structure."""

    evaluated = target.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        matrix = evaluated.matrix_world
        vertices = [tuple(matrix @ vertex.co) for vertex in mesh.vertices]
        triangles = [tuple(triangle.vertices) for triangle in mesh.loop_triangles]
    finally:
        evaluated.to_mesh_clear()

    if not triangles:
        raise ValueError("The target mesh has no triangles")

    normals: list[tuple[float, float, float]] = []
    areas: list[float] = []
    for first, second, third in triangles:
        edge_a = Vector(vertices[second]) - Vector(vertices[first])
        edge_b = Vector(vertices[third]) - Vector(vertices[first])
        cross = edge_a.cross(edge_b)
        area = cross.length * 0.5
        normal = cross.normalized() if area > 0.0 else Vector((0.0, 0.0, 0.0))
        normals.append(tuple(normal))
        areas.append(area)

    coordinates = [Vector(value) for value in vertices]
    minimum = Vector((min(v[i] for v in coordinates) for i in range(3)))
    maximum = Vector((max(v[i] for v in coordinates) for i in range(3)))
    diagonal = max((maximum - minimum).length, 1.0e-9)
    cache = UndercutCache(
        target_name=target.name_full,
        target_pointer=target.as_pointer(),
        vertices=vertices,
        triangles=triangles,
        normals=normals,
        areas=areas,
        adjacency=_make_adjacency(triangles),
        bounds_diagonal=diagonal,
        bvh=BVHTree.FromPolygons(coordinates, triangles, all_triangles=True),
    )
    _SCENE_CACHES[scene.as_pointer()] = cache
    return cache


def direction_vector(direction_item) -> Vector:
    direction_object = direction_item.direction_object
    if direction_object is None:
        raise ValueError(f"Direction {direction_item.name!r} has no arrow object")
    vector = direction_object.matrix_world.to_quaternion() @ Vector((0.0, 0.0, 1.0))
    if vector.length_squared == 0.0:
        raise ValueError(f"Direction {direction_item.name!r} has zero length")
    return vector.normalized()


def detail_threshold_in_blender_units(settings, scene: bpy.types.Scene) -> float:
    return settings.detail_threshold * parameter_length_scale(
        settings.length_units,
        scene.unit_settings.scale_length,
    )


def _ray_obstruction_status(
    cache: UndercutCache,
    start: Vector,
    surface_normal: Vector,
    direction: Vector,
    source_triangle: int,
    ignored_depth: float,
) -> int:
    epsilon = max(cache.bounds_diagonal * 1.0e-7, 1.0e-9)
    # Moving a fraction outward avoids coplanar rays numerically skimming the
    # other triangle of the same tessellated face.
    origin = start + surface_normal * epsilon + direction * epsilon
    travelled = max((origin - start).dot(direction), 0.0)
    maximum_distance = cache.bounds_diagonal * 2.1 + ignored_depth
    obstruction_start: float | None = None
    obstruction_depth = 0
    ignored_obstruction_count = 0
    non_source_hits = 0

    # A correctly oriented closed obstruction is encountered as a back-facing
    # entry followed by a front-facing exit. The detail threshold applies to
    # the projected thickness between those crossings, not to the empty gap
    # before the first hit. Otherwise a large obstruction separated from the
    # source by a tiny gap would incorrectly become green.
    for _ in range(256):
        remaining = maximum_distance - travelled
        if remaining <= 0.0:
            return _RAY_IGNORED if ignored_obstruction_count else _RAY_CLEAR
        location, _normal, triangle, distance = cache.bvh.ray_cast(
            origin, direction, remaining
        )
        if location is None:
            # An entry with no exit is open/inconsistent geometry. It cannot be
            # proven to be a small closed detail, so classify it conservatively.
            if obstruction_depth > 0:
                return _RAY_BLOCKED
            return _RAY_IGNORED if ignored_obstruction_count else _RAY_CLEAR
        travelled += distance
        if triangle != source_triangle:
            non_source_hits += 1
            facing = Vector(_normal).dot(direction)
            if facing < -1.0e-6:
                if obstruction_depth == 0:
                    if ignored_obstruction_count:
                        # More than one obstruction interval is a folded or
                        # repeatedly overlapping path, not one local detail.
                        return _RAY_BLOCKED
                    obstruction_start = travelled
                else:
                    # Entering geometry again before leaving the first volume
                    # is an overlapping-shell condition and must stay red.
                    return _RAY_BLOCKED
                obstruction_depth += 1
            elif facing > 1.0e-6:
                if obstruction_depth == 0:
                    # A front-facing crossing without an entry means the ray
                    # began inside overlapping or inconsistently oriented
                    # geometry. That is not safe to demold.
                    return _RAY_BLOCKED
                obstruction_depth -= 1
                if obstruction_depth == 0:
                    thickness = travelled - obstruction_start
                    if thickness > ignored_depth + epsilon:
                        return _RAY_BLOCKED
                    ignored_obstruction_count += 1
                    obstruction_start = None
            else:
                # A tangential sheet cannot be paired into a measurable small
                # feature. Prefer a false warning over a false green region.
                return _RAY_BLOCKED
        step = max(epsilon, cache.bounds_diagonal * 1.0e-8)
        origin = location + direction * step
        travelled += step

    # Reaching the cap means the ray never found open space despite hundreds
    # of intersections. Treat that pathological path as blocked, not green.
    return _RAY_BLOCKED if non_source_hits else _RAY_CLEAR


def analyze_direction(cache: UndercutCache, direction_item, settings, scene) -> DirectionResult:
    direction = direction_vector(direction_item)
    minimum_dot = sin(settings.minimum_draft_angle)
    threshold = detail_threshold_in_blender_units(settings, scene)
    barycentrics = _SAMPLE_BARYCENTRICS[settings.sample_count]
    statuses: list[int] = []

    for triangle_index, triangle in enumerate(cache.triangles):
        normal = Vector(cache.normals[triangle_index])
        score = normal.dot(direction)
        if score + 1.0e-7 < minimum_dot:
            # It already fails the draft condition, so visibility rays cannot
            # make it releasable. Skipping them is a large speedup on closed,
            # dense meshes and keeps orange (draft) distinct from red (overlap).
            statuses.append(LOW_DRAFT)
            continue

        blocked_samples = 0
        ignored_samples = 0
        vertices = [Vector(cache.vertices[index]) for index in triangle]
        for weights in barycentrics:
            sample = sum(
                (vertex * weight for vertex, weight in zip(vertices, weights)),
                Vector((0.0, 0.0, 0.0)),
            )
            ray_status = _ray_obstruction_status(
                cache, sample, normal, direction, triangle_index, threshold
            )
            if ray_status == _RAY_BLOCKED:
                blocked_samples += 1
            elif ray_status == _RAY_IGNORED:
                ignored_samples += 1

        blocked_ratio = blocked_samples / len(barycentrics)
        if blocked_samples and blocked_ratio >= settings.blocked_sample_ratio:
            statuses.append(BLOCKED)
        elif blocked_samples or ignored_samples:
            # The threshold or coverage setting deliberately accepted at least
            # one intersecting sample. Show that as blue, never plain green.
            statuses.append(IGNORED_DETAIL)
        else:
            statuses.append(ACCESSIBLE)

    statuses, _ignored = filter_small_warning_components(
        statuses,
        cache.adjacency,
        cache.areas,
        threshold * threshold,
    )
    result = DirectionResult(statuses, tuple(direction))
    cache.results[direction_item.uuid] = result
    cache.revision += 1
    _write_stats(direction_item, result)
    _tag_redraw()
    return result


def _write_stats(direction_item, result: DirectionResult) -> None:
    counts = status_counts(result.statuses)
    direction_item.accessible_count = counts[ACCESSIBLE]
    direction_item.low_draft_count = counts[LOW_DRAFT]
    direction_item.blocked_count = counts[BLOCKED]
    direction_item.ignored_count = counts[IGNORED_DETAIL]
    direction_item.analyzed = True

