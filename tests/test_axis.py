import unittest

from formworks_generator.axis import canonical_dimensions


class CanonicalDimensionsTests(unittest.TestCase):
    def test_axis_mappings(self):
        cases = (
            ("Z", (2.0, 3.0, 5.0)),
            ("X", (5.0, 3.0, 2.0)),
            ("Y", (2.0, 5.0, 3.0)),
        )
        for axis, expected in cases:
            with self.subTest(axis=axis):
                result = canonical_dimensions((2.0, 3.0, 5.0), axis)
                self.assertEqual((result.width, result.length, result.height), expected)


    def test_rejects_unknown_axis(self):
        with self.assertRaisesRegex(ValueError, "Unsupported vertical axis"):
            canonical_dimensions((2.0, 3.0, 5.0), "Q")
