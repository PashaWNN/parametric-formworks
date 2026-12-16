import importlib.util
import unittest

from formworks_generator.geometry import generate_formwork
from formworks_generator.models import FormworkParameters, ModelDimensions


@unittest.skipUnless(importlib.util.find_spec("build123d"), "build123d is not installed")
class GeometryIntegrationTests(unittest.TestCase):
    def test_reference_geometry_and_inner_volume(self):
        result = generate_formwork(
            ModelDimensions(14.2, 21.6, 15.3), FormworkParameters()
        )

        self.assertGreater(len(result.vertices), 100)
        self.assertGreater(len(result.triangles), 100)
        self.assertTrue(all(len(face) == 3 for face in result.triangles))
        self.assertAlmostEqual(result.inner_volume, 22615.41427169682, places=6)
