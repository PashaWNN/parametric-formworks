"""Run active analysis and audit green center rays in the currently open file."""

from __future__ import annotations

import importlib
from time import perf_counter

import bpy
from mathutils import Vector


def trace_hits(cache, start, normal, direction, source_triangle):
    epsilon = max(cache.bounds_diagonal * 1.0e-7, 1.0e-9)
    origin = start + normal * epsilon + direction * epsilon
    travelled = max((origin - start).dot(direction), 0.0)
    maximum = cache.bounds_diagonal * 2.1
    hits = []
    for _ in range(256):
        location, hit_normal, triangle, distance = cache.bvh.ray_cast(
            origin, direction, maximum - travelled
        )
        if location is None:
            break
        travelled += distance
        if triangle != source_triangle:
            hits.append((travelled, Vector(hit_normal).dot(direction), triangle))
        step = max(epsilon, cache.bounds_diagonal * 1.0e-8)
        origin = location + direction * step
        travelled += step
        if travelled >= maximum:
            break
    return hits


def main() -> None:
    scene = bpy.context.scene
    settings = scene.formworks_undercut
    target = settings.target_object
    index = min(settings.active_direction_index, len(settings.directions) - 1)
    item = settings.directions[index]
    package = settings.__class__.__module__.rsplit(".", 1)[0]
    analysis = importlib.import_module(package + ".undercut_analysis")

    started = perf_counter()
    cache = analysis.build_cache(scene, target, bpy.context.evaluated_depsgraph_get())
    print(
        "DIAG_CACHE",
        f"triangles={len(cache.triangles)}",
        f"seconds={perf_counter() - started:.3f}",
        flush=True,
    )
    started = perf_counter()
    result = analysis.analyze_direction(cache, item, settings, scene)
    print(
        "DIAG_ANALYSIS",
        f"seconds={perf_counter() - started:.3f}",
        f"accessible={item.accessible_count}",
        f"draft={item.low_draft_count}",
        f"blocked={item.blocked_count}",
        f"ignored={item.ignored_count}",
        flush=True,
    )

    direction = analysis.direction_vector(item)
    threshold = analysis.detail_threshold_in_blender_units(settings, scene)
    accessible = analysis.ACCESSIBLE
    stride = max(1, len(cache.triangles) // 50000)
    audited = 0
    intersecting_green = 0
    missed_deep_entry = 0
    repeated_green = 0
    examples = []
    intersecting_examples = []
    started = perf_counter()
    for triangle_index in range(0, len(cache.triangles), stride):
        if result.statuses[triangle_index] != accessible:
            continue
        triangle = cache.triangles[triangle_index]
        vertices = [Vector(cache.vertices[vertex]) for vertex in triangle]
        center = sum(vertices, Vector()) / 3.0
        normal = Vector(cache.normals[triangle_index])
        hits = trace_hits(cache, center, normal, direction, triangle_index)
        audited += 1
        if hits:
            intersecting_green += 1
            if len(intersecting_examples) < 20:
                intersecting_examples.append(
                    (
                        triangle_index,
                        tuple(round(value, 7) for value in center),
                        [(round(distance, 7), round(facing, 5), hit_triangle) for distance, facing, hit_triangle in hits[:20]],
                    )
                )
        deep_entries = [hit for hit in hits if hit[1] < -1.0e-6 and hit[0] > threshold]
        entry_count = sum(hit[1] < -1.0e-6 for hit in hits)
        if entry_count > 1:
            repeated_green += 1
        if deep_entries:
            missed_deep_entry += 1
            if len(examples) < 20:
                examples.append(
                    (
                        triangle_index,
                        tuple(round(value, 7) for value in center),
                        [(round(distance, 7), round(facing, 5), hit_triangle) for distance, facing, hit_triangle in hits[:20]],
                    )
                )
    print(
        "DIAG_GREEN_AUDIT",
        f"stride={stride}",
        f"audited={audited}",
        f"with_hits={intersecting_green}",
        f"missed_deep_entry={missed_deep_entry}",
        f"repeated_green={repeated_green}",
        f"seconds={perf_counter() - started:.3f}",
        flush=True,
    )
    for example in examples:
        print("DIAG_EXAMPLE", example, flush=True)
    for example in intersecting_examples:
        print("DIAG_GREEN_HITS", example, flush=True)


if __name__ == "__main__":
    main()
