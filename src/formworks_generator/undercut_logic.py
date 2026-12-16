"""Blender-independent logic shared by the undercut analysis tools."""

from __future__ import annotations

from collections import deque
from typing import Iterable, Sequence


ACCESSIBLE = 0
LOW_DRAFT = 1
BLOCKED = 2
IGNORED_DETAIL = 3


def is_releasable(status: int) -> bool:
    """Return whether a triangle can release in the analyzed direction."""

    return status in {ACCESSIBLE, IGNORED_DETAIL}


def filter_small_warning_components(
    statuses: Sequence[int],
    adjacency: Sequence[Sequence[int]],
    triangle_areas: Sequence[float],
    maximum_area: float,
) -> tuple[list[int], int]:
    """Mark isolated warning islands smaller than ``maximum_area`` as detail.

    Connectivity is evaluated only through non-releasable warning triangles.
    This deliberately leaves a small feature attached to a large undercut
    region visible: in that situation it is part of the same manufacturing
    problem, not an isolated scan or tessellation artifact. Detail already
    accepted by a ray threshold is not folded back into warning components.
    """

    filtered = list(statuses)
    if maximum_area <= 0.0:
        return filtered, 0

    visited = [False] * len(filtered)
    ignored = 0
    for seed, seed_status in enumerate(filtered):
        if visited[seed] or is_releasable(seed_status):
            continue

        component: list[int] = []
        area = 0.0
        queue = deque([seed])
        visited[seed] = True
        while queue:
            triangle = queue.popleft()
            component.append(triangle)
            area += triangle_areas[triangle]
            for neighbor in adjacency[triangle]:
                if not visited[neighbor] and not is_releasable(filtered[neighbor]):
                    visited[neighbor] = True
                    queue.append(neighbor)

        if area <= maximum_area:
            for triangle in component:
                filtered[triangle] = IGNORED_DETAIL
            ignored += len(component)

    return filtered, ignored


def combined_accessibility_color(
    statuses: Sequence[int],
    direction_colors: Sequence[Sequence[float]],
    unavailable_color: Sequence[float] = (0.92, 0.04, 0.06),
) -> tuple[float, float, float]:
    """Color accessibility across selected directions.

    One releasable direction retains its own identifying color. Two or more
    releasable directions are averaged and lightened so overlap regions remain
    visually distinct from every individual direction.
    """

    accessible_colors = [
        color
        for status, color in zip(statuses, direction_colors)
        if is_releasable(status)
    ]
    if not accessible_colors:
        return tuple(unavailable_color[:3])
    if len(accessible_colors) == 1:
        return tuple(accessible_colors[0][:3])

    count = len(accessible_colors)
    average = [
        sum(color[channel] for color in accessible_colors) / count
        for channel in range(3)
    ]
    # More simultaneous directions move progressively closer to white.
    white_mix = min(0.35 + 0.08 * (count - 2), 0.67)
    return tuple(value * (1.0 - white_mix) + white_mix for value in average)


def status_counts(statuses: Iterable[int]) -> dict[int, int]:
    counts = {ACCESSIBLE: 0, LOW_DRAFT: 0, BLOCKED: 0, IGNORED_DETAIL: 0}
    for status in statuses:
        counts[status] = counts.get(status, 0) + 1
    return counts
