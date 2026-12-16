import unittest

from formworks_generator.models import FormworkParameters, ModelDimensions


class ModelTests(unittest.TestCase):
    def test_default_parameters_accept_reference_dimensions(self):
        FormworkParameters().validate_for(ModelDimensions(14.2, 21.6, 15.3))


    def test_model_dimensions_must_be_positive(self):
        with self.assertRaisesRegex(ValueError, "positive dimensions"):
            ModelDimensions(10.0, 0.0, 5.0).validate()


    def test_corner_radius_must_fit_inner_profile(self):
        with self.assertRaisesRegex(ValueError, "Corner radius"):
            FormworkParameters(offset=0.0, corner_radius=6.0).validate_for(
                ModelDimensions(10.0, 20.0, 5.0)
            )
