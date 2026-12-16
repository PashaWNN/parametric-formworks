import unittest

from formworks_generator.units import parameter_length_scale


class ParameterUnitTests(unittest.TestCase):
    def test_millimeters_in_meter_scale_scene(self):
        self.assertEqual(parameter_length_scale("MILLIMETERS", 1.0), 0.001)

    def test_millimeters_in_millimeter_scale_scene(self):
        self.assertEqual(parameter_length_scale("MILLIMETERS", 0.001), 1.0)

    def test_blender_units_are_not_converted(self):
        self.assertEqual(parameter_length_scale("BLENDER_UNITS", 1.0), 1.0)

    def test_rejects_zero_scene_scale(self):
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            parameter_length_scale("MILLIMETERS", 0.0)

