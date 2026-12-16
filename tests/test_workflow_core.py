from __future__ import annotations

import unittest

from mold_workflow.core import affected_stages, millimeters_per_blender_unit, normalized_vector


class WorkflowCoreTests(unittest.TestCase):
    def test_direction_change_does_not_discard_preparation(self):
        stages = affected_stages("DIRECTION")
        self.assertNotIn("PREPARE", stages)
        self.assertIn("ANALYZE", stages)
        self.assertIn("GROW", stages)

    def test_block_change_preserves_source_analysis_and_regions(self):
        stages = affected_stages("BLOCK")
        self.assertNotIn("ANALYZE", stages)
        self.assertNotIn("REGIONS", stages)
        self.assertIn("PARTS", stages)

    def test_names_and_overlay_selection_have_no_geometric_dependents(self):
        self.assertEqual(affected_stages("LABEL"), ())
        self.assertEqual(affected_stages("SELECTION"), ())

    def test_units_and_direction_validation(self):
        self.assertEqual(millimeters_per_blender_unit(0.001), 1.0)
        self.assertEqual(millimeters_per_blender_unit(1.0), 1000.0)
        self.assertEqual(normalized_vector((0, -5, 0)), (0.0, -1.0, 0.0))
        with self.assertRaises(ValueError):
            normalized_vector((0, 0, 0))
        with self.assertRaises(ValueError):
            millimeters_per_blender_unit(0)


if __name__ == "__main__":
    unittest.main()
