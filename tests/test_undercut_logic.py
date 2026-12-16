from __future__ import annotations

import unittest

from formworks_generator.undercut_logic import (
    ACCESSIBLE,
    BLOCKED,
    IGNORED_DETAIL,
    LOW_DRAFT,
    combined_accessibility_color,
    filter_small_warning_components,
)


class DetailFilteringTests(unittest.TestCase):
    def test_filters_only_small_disconnected_warning_island(self):
        statuses = [ACCESSIBLE, BLOCKED, BLOCKED, ACCESSIBLE, LOW_DRAFT]
        adjacency = [(1,), (0, 2), (1,), (4,), (3,)]
        areas = [4.0, 0.1, 0.1, 4.0, 2.0]

        filtered, ignored = filter_small_warning_components(
            statuses, adjacency, areas, maximum_area=0.25
        )

        self.assertEqual(
            filtered,
            [ACCESSIBLE, IGNORED_DETAIL, IGNORED_DETAIL, ACCESSIBLE, LOW_DRAFT],
        )
        self.assertEqual(ignored, 2)

    def test_zero_threshold_disables_component_filter(self):
        statuses = [ACCESSIBLE, BLOCKED]
        filtered, ignored = filter_small_warning_components(
            statuses, [(1,), (0,)], [1.0, 0.001], maximum_area=0.0
        )
        self.assertEqual(filtered, statuses)
        self.assertEqual(ignored, 0)

    def test_previously_ignored_detail_does_not_join_warning_component(self):
        statuses = [BLOCKED, IGNORED_DETAIL, LOW_DRAFT]
        filtered, ignored = filter_small_warning_components(
            statuses,
            [(1,), (0, 2), (1,)],
            [0.1, 10.0, 2.0],
            maximum_area=0.25,
        )
        self.assertEqual(filtered, [IGNORED_DETAIL, IGNORED_DETAIL, LOW_DRAFT])
        self.assertEqual(ignored, 1)


class CombinedAccessibilityTests(unittest.TestCase):
    def test_uses_direction_color_when_only_one_direction_releases(self):
        color = combined_accessibility_color(
            [ACCESSIBLE, BLOCKED],
            [(0.2, 0.4, 0.6), (1.0, 0.0, 0.0)],
        )
        self.assertEqual(color, (0.2, 0.4, 0.6))

    def test_lightens_blend_when_several_directions_release(self):
        color = combined_accessibility_color(
            [ACCESSIBLE, IGNORED_DETAIL],
            [(1.0, 0.0, 0.0), (0.0, 0.0, 1.0)],
        )
        self.assertEqual(color, (0.675, 0.35, 0.675))

    def test_uses_red_when_no_direction_releases(self):
        color = combined_accessibility_color(
            [BLOCKED, LOW_DRAFT],
            [(0.0, 1.0, 0.0), (0.0, 0.0, 1.0)],
        )
        self.assertEqual(color, (0.92, 0.04, 0.06))


if __name__ == "__main__":
    unittest.main()
